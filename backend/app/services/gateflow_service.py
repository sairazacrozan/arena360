"""Deterministic GateFlow queue estimation, forecasting, recommendation, and simulation engine.

Note: All forecasts and wait estimates use deterministic queue-balance equations and
exponential smoothing heuristics (explicitly NOT a trained machine learning model).
Simulated updates write demonstration telemetry rows only.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import random
import uuid
from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import (
    CongestionAlert,
    EntranceGate,
    GateQueueSnapshot,
    GateRedistributionAllocation,
    Ticket,
    TicketGateEligibility,
    User,
    Venue,
)
from app.schemas.gateflow import (
    AdminGateUpdateRequest,
    AdminSuggestionSchema,
    CongestionAlertDetailSchema,
    GateExclusionReasonSchema,
    GateFlowGateStatusSchema,
    GateFlowSummarySchema,
    GateForecastHorizonSchema,
    GateForecastResponse,
    GateRecommendationCandidateSchema,
    GateRecommendationRequest,
    GateRecommendationResponse,
    GateScoreBreakdownSchema,
    GateSnapshotPointSchema,
    SimulateQueuesRequest,
    SimulateQueuesResponse,
    VenueGateFlowResponse,
)
from app.security import AuthenticatedUser
from app.services import realtime_service, redis_service
from seed import SEED_VENUES

IST = timezone(timedelta(hours=5, minutes=30))
FORECAST_HORIZONS = (5, 15, 30)
EMA_ALPHA = 0.45
MIN_HISTORY_FOR_MODERATE_CONFIDENCE = 3


@dataclass(frozen=True)
class GateFlowThresholds:
    moderate_wait_mins: float = 5.0
    high_wait_mins: float = 10.0
    critical_wait_mins: float = 16.0
    moderate_util: float = 0.35
    high_util: float = 0.60
    critical_util: float = 0.85


@dataclass(frozen=True)
class RecommendationWeights:
    wait_mins: float = 0.45
    walk_mins: float = 0.25
    forecast_wait_mins: float = 0.20
    capacity_pressure: float = 0.10

    def as_dict(self) -> dict[str, float]:
        return {
            "wait_minutes": self.wait_mins,
            "walking_minutes": self.walk_mins,
            "forecast_15m_wait_minutes": self.forecast_wait_mins,
            "capacity_pressure_penalty": self.capacity_pressure,
        }


DEFAULT_THRESHOLDS = GateFlowThresholds()
DEFAULT_WEIGHTS = RecommendationWeights()

CONGESTION_LABELS = {
    "low": "Short Queue",
    "moderate": "Moderate Queue",
    "high": "Busy Queue",
    "critical": "Critical Congestion",
    "unavailable": "Unavailable",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _ist_label(dt: datetime) -> str:
    return f"{dt.astimezone(IST).strftime('%H:%M IST')} (Demo)"


def calculate_processing_capacity(
    active_counters: int,
    processing_rate_per_counter: float,
    operating_status: str,
) -> float:
    """capacity = active_counters * processing_rate_per_counter (0.0 if closed/restricted/zero)."""
    if operating_status in ("Closed", "Restricted"):
        return 0.0
    if active_counters <= 0 or processing_rate_per_counter <= 0:
        return 0.0
    return round(float(active_counters) * float(processing_rate_per_counter), 2)


def calculate_estimated_wait(
    queue_length: int,
    processing_capacity: float,
    operating_status: str,
) -> float | None:
    """estimated_wait = queue_length / capacity. Returns None for closed/zero-capacity gates."""
    if operating_status in ("Closed", "Restricted") or processing_capacity <= 0.0:
        return None
    if queue_length <= 0:
        return 0.0
    return round(float(queue_length) / processing_capacity, 1)


def classify_congestion(
    estimated_wait_minutes: float | None,
    effective_queue_length: int,
    queue_capacity: int,
    operating_status: str,
    thresholds: GateFlowThresholds = DEFAULT_THRESHOLDS,
) -> str:
    """Classify congestion level into low, moderate, high, critical, or unavailable."""
    if operating_status in ("Closed", "Restricted") or estimated_wait_minutes is None:
        return "unavailable"
    utilization = (
        float(effective_queue_length) / float(queue_capacity)
        if queue_capacity > 0
        else 1.0
    )
    if (
        estimated_wait_minutes >= thresholds.critical_wait_mins
        or utilization >= thresholds.critical_util
    ):
        return "critical"
    if (
        estimated_wait_minutes >= thresholds.high_wait_mins
        or utilization >= thresholds.high_util
    ):
        return "high"
    if (
        estimated_wait_minutes >= thresholds.moderate_wait_mins
        or utilization >= thresholds.moderate_util
    ):
        return "moderate"
    return "low"


def _status_from_congestion(congestion_level: str, current_status: str) -> str:
    if current_status in ("Closed", "Restricted"):
        return current_status
    mapping = {
        "low": "Optimal",
        "moderate": "Moderate",
        "high": "Busy",
        "critical": "High Load",
        "unavailable": "Closed",
    }
    return mapping.get(congestion_level, "Moderate")


def compute_smoothed_arrival_rate(
    snapshots: list[GateQueueSnapshot],
    fallback_arrival_rate: float,
) -> tuple[float, str, str]:
    """Compute EMA arrival rate when >= 3 snapshots exist; else return low-confidence fallback."""
    if len(snapshots) < MIN_HISTORY_FOR_MODERATE_CONFIDENCE:
        return (
            round(float(fallback_arrival_rate), 2),
            "low",
            "Insufficient historical queue snapshots (< 3); using current estimated arrival rate.",
        )

    rates: list[float] = []
    for snap in snapshots:
        if snap.arrival_rate_per_min and snap.arrival_rate_per_min > 0:
            rates.append(float(snap.arrival_rate_per_min))
        else:
            rates.append(float(fallback_arrival_rate))

    ema = rates[0]
    for rate in rates[1:]:
        ema = EMA_ALPHA * rate + (1.0 - EMA_ALPHA) * ema

    return (
        round(ema, 2),
        "moderate",
        f"Deterministic exponential smoothing across {len(snapshots)} historical queue snapshots (non-ML).",
    )


def compute_forecasts(
    effective_queue: int,
    arrival_rate: float,
    capacity: float,
    queue_capacity: int,
    operating_status: str,
    base_confidence: str,
    thresholds: GateFlowThresholds = DEFAULT_THRESHOLDS,
) -> list[GateForecastHorizonSchema]:
    """predicted_queue = max(0, current_queue + (arrival_rate - capacity) * forecast_minutes)."""
    if operating_status in ("Closed", "Restricted") or capacity <= 0:
        return [
            GateForecastHorizonSchema(
                horizon_minutes=h,
                predicted_queue_length=effective_queue,
                predicted_wait_minutes=None,
                predicted_congestion="unavailable",
                confidence="unavailable",
            )
            for h in FORECAST_HORIZONS
        ]

    results: list[GateForecastHorizonSchema] = []
    for h in FORECAST_HORIZONS:
        predicted_q = max(
            0, round(float(effective_queue) + (float(arrival_rate) - float(capacity)) * h)
        )
        predicted_wait = round(predicted_q / capacity, 1)
        predicted_cong = classify_congestion(
            predicted_wait,
            predicted_q,
            queue_capacity,
            operating_status,
            thresholds=thresholds,
        )
        results.append(
            GateForecastHorizonSchema(
                horizon_minutes=h,
                predicted_queue_length=predicted_q,
                predicted_wait_minutes=predicted_wait,
                predicted_congestion=predicted_cong,
                confidence=base_confidence,
            )
        )
    return results


def compute_gate_score(
    estimated_wait: float,
    walk_time_mins: int,
    predicted_15m_wait: float,
    effective_queue: int,
    queue_capacity: int,
    weights: RecommendationWeights = DEFAULT_WEIGHTS,
) -> GateScoreBreakdownSchema:
    util_penalty_mins = (
        (float(effective_queue) / float(queue_capacity)) * 10.0
        if queue_capacity > 0
        else 10.0
    )
    wait_comp = round(weights.wait_mins * estimated_wait, 2)
    walk_comp = round(weights.walk_mins * float(walk_time_mins), 2)
    forecast_comp = round(weights.forecast_wait_mins * predicted_15m_wait, 2)
    cap_comp = round(weights.capacity_pressure * util_penalty_mins, 2)
    total = round(wait_comp + walk_comp + forecast_comp + cap_comp, 2)
    return GateScoreBreakdownSchema(
        wait_component=wait_comp,
        walk_component=walk_comp,
        forecast_component=forecast_comp,
        capacity_component=cap_comp,
        total_score=total,
    )


def _get_venue_or_404(db: Session, venue_id: str) -> Venue:
    venue = db.scalar(select(Venue).where(Venue.id == venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{venue_id}' was not found.",
        )
    return venue


def _get_gate_for_venue_or_error(db: Session, venue_id: str, gate_id: str) -> EntranceGate:
    gate = db.scalar(select(EntranceGate).where(EntranceGate.id == gate_id))
    if gate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entrance gate '{gate_id}' was not found.",
        )
    if gate.venue_id != venue_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Gate '{gate_id}' does not belong to venue '{venue_id}'.",
        )
    return gate


def _prune_expired_allocations(db: Session, venue_id: str, now_utc: datetime) -> None:
    db.execute(
        delete(GateRedistributionAllocation).where(
            GateRedistributionAllocation.venue_id == venue_id,
            GateRedistributionAllocation.expires_at <= now_utc,
        )
    )


def _active_allocations_map(db: Session, venue_id: str, now_utc: datetime) -> dict[str, int]:
    rows = db.execute(
        select(
            GateRedistributionAllocation.gate_id,
            func.coalesce(func.sum(GateRedistributionAllocation.allocated_visitors), 0),
        )
        .where(
            GateRedistributionAllocation.venue_id == venue_id,
            GateRedistributionAllocation.expires_at > now_utc,
        )
        .group_by(GateRedistributionAllocation.gate_id)
    ).all()
    return {gate_id: int(total) for gate_id, total in rows}


def _evaluate_gate_status(
    gate: EntranceGate,
    snapshots: list[GateQueueSnapshot],
    active_allocations: int,
    is_eligible: bool,
    now_utc: datetime,
    stale_threshold_mins: int,
) -> GateFlowGateStatusSchema:
    capacity = calculate_processing_capacity(
        gate.open_counters,
        gate.processing_rate_per_counter,
        gate.operating_status,
    )
    effective_queue = gate.queue_length + active_allocations
    est_wait = calculate_estimated_wait(effective_queue, capacity, gate.operating_status)
    is_available = est_wait is not None

    age_mins = max(
        0.0,
        round((now_utc - _as_utc(gate.last_telemetry_at)).total_seconds() / 60.0, 1),
    )
    is_stale = age_mins > float(stale_threshold_mins)
    freshness = "stale" if is_stale else "fresh"

    smoothed_arrival, base_conf, conf_reason = compute_smoothed_arrival_rate(
        snapshots, gate.estimated_arrival_rate
    )
    forecasts = compute_forecasts(
        effective_queue=effective_queue,
        arrival_rate=smoothed_arrival,
        capacity=capacity,
        queue_capacity=gate.queue_capacity,
        operating_status=gate.operating_status,
        base_confidence=base_conf,
    )

    congestion = classify_congestion(
        est_wait,
        effective_queue,
        gate.queue_capacity,
        gate.operating_status,
    )

    if not is_available:
        eligibility_reason = "This entrance is temporarily unavailable."
        conf_label = "unavailable"
        conf_reason = "Gate is currently closed or has zero active processing capacity."
    elif not is_eligible:
        eligibility_reason = "Your ticket is not valid for this gate."
        conf_label = base_conf
    else:
        eligibility_reason = "Valid for your pass"
        conf_label = base_conf

    wait_display = "Unavailable" if est_wait is None else f"{round(est_wait)} mins"
    util_pct = (
        round(min(100.0, (float(effective_queue) / float(gate.queue_capacity)) * 100.0), 1)
        if gate.queue_capacity > 0
        else 100.0
    )

    return GateFlowGateStatusSchema(
        id=gate.id,
        venue_id=gate.venue_id,
        name=gate.name,
        short_name=gate.short_name,
        zone=gate.zone,
        operating_status=gate.operating_status,
        is_available=is_available,
        queue_length=gate.queue_length,
        active_allocations=active_allocations,
        effective_queue_length=effective_queue,
        queue_capacity=gate.queue_capacity,
        utilization_percent=util_pct,
        open_counters=gate.open_counters,
        total_counters=gate.total_counters,
        processing_rate_per_counter=round(float(gate.processing_rate_per_counter), 2),
        processing_capacity_per_min=capacity,
        estimated_arrival_rate=round(float(gate.estimated_arrival_rate), 2),
        estimated_wait_minutes=est_wait,
        wait_display=wait_display,
        walk_time_mins=gate.walk_time_mins,
        congestion_level=congestion,
        friendly_congestion_label=CONGESTION_LABELS.get(congestion, "Moderate Queue"),
        is_accessible=gate.is_accessible,
        accessibility_detail=gate.accessibility_detail,
        directions=gate.directions,
        map_x=gate.map_x,
        map_y=gate.map_y,
        is_eligible=is_eligible,
        eligibility_reason=eligibility_reason,
        telemetry_source=gate.telemetry_source,
        last_telemetry_at=_as_utc(gate.last_telemetry_at),
        telemetry_age_minutes=age_mins,
        is_stale=is_stale,
        freshness_status=freshness,
        forecasts=forecasts,
        forecast_confidence=conf_label,
        forecast_confidence_reason=conf_reason,
    )


def _sync_alerts_for_venue(
    db: Session,
    venue: Venue,
    gate_statuses: list[GateFlowGateStatusSchema],
    now_utc: datetime,
) -> list[CongestionAlert]:
    """Evaluate alerts and deduplicate ongoing conditions via dedup_key."""
    created_alerts: list[CongestionAlert] = []
    desired: dict[str, dict] = {}
    ts_label = _ist_label(now_utc)

    for g in gate_statuses:
        if not g.is_available:
            key = f"{venue.id}:{g.id}:gate_unavailable"
            desired[key] = {
                "gate_id": g.id,
                "alert_type": "gate_unavailable",
                "title": f"{g.short_name} Unavailable",
                "severity": "High Load",
                "detail": (
                    f"{g.name} is {g.operating_status.lower()} with {g.open_counters}/{g.total_counters} "
                    "active counters; exclude from visitor recommendations."
                ),
            }
        elif g.congestion_level == "critical":
            key = f"{venue.id}:{g.id}:critical_congestion"
            desired[key] = {
                "gate_id": g.id,
                "alert_type": "critical_congestion",
                "title": f"{g.short_name} Critical Queue Threshold Exceeded",
                "severity": "Critical",
                "detail": (
                    f"Estimated wait reached {g.wait_display} ({g.effective_queue_length}/{g.queue_capacity} capacity)."
                ),
            }
        else:
            f15 = next((f for f in g.forecasts if f.horizon_minutes == 15), None)
            if (
                f15 is not None
                and f15.predicted_queue_length >= g.effective_queue_length + 25
                and f15.predicted_congestion in ("high", "critical")
            ):
                key = f"{venue.id}:{g.id}:rising_trend"
                desired[key] = {
                    "gate_id": g.id,
                    "alert_type": "rising_trend",
                    "title": f"{g.short_name} Rising Queue Trend",
                    "severity": "Rising Queue",
                    "detail": (
                        f"Projected to grow from {g.effective_queue_length} to {f15.predicted_queue_length} "
                        "guests within 15 minutes."
                    ),
                }

        if g.is_stale:
            key = f"{venue.id}:{g.id}:stale_telemetry"
            desired[key] = {
                "gate_id": g.id,
                "alert_type": "stale_telemetry",
                "title": f"{g.short_name} Telemetry Delayed",
                "severity": "Rising Queue",
                "detail": (
                    f"Last simulated telemetry update was {g.telemetry_age_minutes:.0f} minutes ago."
                ),
            }

    existing_active = list(
        db.scalars(
            select(CongestionAlert).where(
                CongestionAlert.venue_id == venue.id,
                CongestionAlert.is_active.is_(True),
            )
        )
    )

    by_dedup: dict[str, CongestionAlert] = {}
    for al in existing_active:
        key = al.dedup_key or (
            f"{venue.id}:{al.gate_id}:{al.alert_type}" if al.gate_id else f"legacy:{al.id}"
        )
        al.dedup_key = key
        by_dedup[key] = al

    # Resolve alerts whose condition cleared
    for key, al in by_dedup.items():
        if key not in desired and not key.startswith("legacy:"):
            al.is_active = False

    # Update ongoing deduplicated alerts or create new ones
    for key, spec in desired.items():
        if key in by_dedup:
            al = by_dedup[key]
            al.title = spec["title"]
            al.severity = spec["severity"]
            al.detail = spec["detail"]
            al.timestamp_label = ts_label
        else:
            new_alert = CongestionAlert(
                id=f"al-{uuid.uuid4().hex[:10]}",
                venue_id=venue.id,
                gate_id=spec["gate_id"],
                alert_type=spec["alert_type"],
                dedup_key=key,
                title=spec["title"],
                severity=spec["severity"],
                detail=spec["detail"],
                timestamp_label=ts_label,
                is_active=True,
                is_acknowledged=False,
                is_demo=True,
            )
            db.add(new_alert)
            created_alerts.append(new_alert)
    return created_alerts


def _build_admin_suggestions(
    gate_statuses: list[GateFlowGateStatusSchema],
) -> list[AdminSuggestionSchema]:
    suggestions: list[AdminSuggestionSchema] = []
    open_low_gates = [
        g
        for g in gate_statuses
        if g.is_available and g.congestion_level in ("low", "moderate")
    ]
    open_low_gates.sort(key=lambda g: g.estimated_wait_minutes or 999.0)
    best_relief = open_low_gates[0] if open_low_gates else None

    for g in gate_statuses:
        if g.congestion_level in ("high", "critical"):
            if g.open_counters < g.total_counters:
                suggestions.append(
                    AdminSuggestionSchema(
                        id=f"sug-counter-{g.id}",
                        gate_id=g.id,
                        action_type="open_counter",
                        priority="High" if g.congestion_level == "critical" else "Medium",
                        title=f"Open an additional counter at {g.short_name}",
                        detail=(
                            f"Activate counter {g.open_counters + 1} of {g.total_counters} "
                            f"to increase capacity by +{g.processing_rate_per_counter:.0f} guests/min."
                        ),
                    )
                )
            if best_relief and best_relief.id != g.id:
                suggestions.append(
                    AdminSuggestionSchema(
                        id=f"sug-redirect-{g.id}",
                        gate_id=g.id,
                        suggested_gate_id=best_relief.id,
                        action_type="redirect_visitors",
                        priority="High" if g.congestion_level == "critical" else "Medium",
                        title=f"Redirect eligible visitors from {g.short_name} to {best_relief.short_name}",
                        detail=(
                            f"{best_relief.short_name} has a {best_relief.wait_display} wait vs. "
                            f"{g.wait_display} at {g.short_name}."
                        ),
                    )
                )
            if g.utilization_percent >= 85.0 or g.congestion_level == "critical":
                suggestions.append(
                    AdminSuggestionSchema(
                        id=f"sug-pause-{g.id}",
                        gate_id=g.id,
                        action_type="pause_recommendations",
                        priority="High",
                        title=f"Temporarily stop recommending {g.short_name}",
                        detail=(
                            f"Gate is at {g.utilization_percent}% safe capacity; GateFlow excludes or penalizes it automatically."
                        ),
                    )
                )

    available_gates = [g for g in gate_statuses if g.is_available]
    if not available_gates or all(g.congestion_level in ("high", "critical") for g in available_gates):
        suggestions.append(
            AdminSuggestionSchema(
                id="sug-staff-assist",
                gate_id=None,
                action_type="request_staff",
                priority="High",
                title="Request additional venue gate staff",
                detail="All open entrances are experiencing high demand; deploy mobile scanners and queue hosts.",
            )
        )

    return suggestions


def _record_gate_snapshot(db: Session, gate: EntranceGate, now_utc: datetime) -> None:
    cap = calculate_processing_capacity(
        gate.open_counters, gate.processing_rate_per_counter, gate.operating_status
    )
    est_wait = calculate_estimated_wait(gate.queue_length, cap, gate.operating_status)
    db.add(
        GateQueueSnapshot(
            venue_id=gate.venue_id,
            gate_id=gate.id,
            queue_length=gate.queue_length,
            estimated_wait_minutes=max(0, round(est_wait)) if est_wait is not None else 0,
            processing_rate_per_min=max(0, round(cap)),
            arrival_rate_per_min=float(gate.estimated_arrival_rate),
            active_counters=gate.open_counters,
            telemetry_source=gate.telemetry_source,
            recorded_at=now_utc,
            is_demo=True,
        )
    )


def _sync_gate_derived_columns(gate: EntranceGate) -> None:
    cap = calculate_processing_capacity(
        gate.open_counters, gate.processing_rate_per_counter, gate.operating_status
    )
    est_wait = calculate_estimated_wait(gate.queue_length, cap, gate.operating_status)
    gate.processing_rate_per_min = max(0, round(cap))
    gate.wait_minutes = max(0, round(est_wait)) if est_wait is not None else 0
    cong = classify_congestion(
        est_wait, gate.queue_length, gate.queue_capacity, gate.operating_status
    )
    gate.operating_status = _status_from_congestion(cong, gate.operating_status)


def _resolve_ticket_for_gateflow(
    db: Session,
    venue_id: str,
    ticket_id: str | None,
    actor: AuthenticatedUser | None,
) -> Ticket | None:
    if ticket_id is not None:
        if actor is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Please sign in to check recommendations for your personal pass.",
            )
        ticket = db.scalar(select(Ticket).where(Ticket.id == ticket_id))
        if ticket is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket '{ticket_id}' was not found.",
            )
        if ticket.venue_id != venue_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ticket '{ticket_id}' does not belong to venue '{venue_id}'.",
            )
        if actor.role == "visitor" and ticket.user_id != actor.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you cannot select another person's pass.",
            )
        if actor.role in ("admin", "gate_staff") and ticket.venue_id != actor.venue_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-venue pass access is not permitted.",
            )
        return ticket

    if actor is not None and actor.role == "visitor":
        from app.services.ticket_service import evaluate_ticket_validity

        candidates = list(
            db.scalars(
                select(Ticket)
                .where(Ticket.venue_id == venue_id, Ticket.user_id == actor.user_id)
                .order_by(Ticket.created_at.desc(), Ticket.id.asc())
            )
        )
        if not candidates:
            return None
        now_utc = _utc_now()
        valid_ticket = next(
            (t for t in candidates if evaluate_ticket_validity(t, now_utc)[0]),
            None,
        )
        return valid_ticket or candidates[0]
    return None


def get_venue_gateflow(
    db: Session,
    venue_id: str,
    ticket_id: str | None = None,
    actor: AuthenticatedUser | None = None,
) -> VenueGateFlowResponse:
    settings = get_settings()
    is_public_cacheable = ticket_id is None and actor is None
    cache_key = f"gateflow:{venue_id}:public"
    if is_public_cacheable:
        cached = redis_service.sync_get_json(cache_key)
        if isinstance(cached, dict):
            return VenueGateFlowResponse.model_validate(cached)

    venue = _get_venue_or_404(db, venue_id)
    now_utc = _utc_now()

    resolved_ticket = _resolve_ticket_for_gateflow(db, venue_id, ticket_id, actor)
    resolved_ticket_id = resolved_ticket.id if resolved_ticket else None

    _prune_expired_allocations(db, venue_id, now_utc)
    alloc_map = _active_allocations_map(db, venue_id, now_utc)

    gates = list(
        db.scalars(
            select(EntranceGate)
            .where(EntranceGate.venue_id == venue_id)
            .order_by(EntranceGate.id.asc())
        )
    )

    elig_map: dict[str, bool] = {}
    if resolved_ticket_id:
        elig_rows = list(
            db.scalars(
                select(TicketGateEligibility).where(
                    TicketGateEligibility.venue_id == venue_id,
                    TicketGateEligibility.ticket_id == resolved_ticket_id,
                )
            )
        )
        elig_map = {row.gate_id: row.is_eligible for row in elig_rows}

    snapshots = list(
        db.scalars(
            select(GateQueueSnapshot)
            .where(GateQueueSnapshot.venue_id == venue_id)
            .order_by(GateQueueSnapshot.recorded_at.asc(), GateQueueSnapshot.id.asc())
        )
    )
    snaps_by_gate: dict[str, list[GateQueueSnapshot]] = {}
    for snap in snapshots:
        snaps_by_gate.setdefault(snap.gate_id, []).append(snap)

    gate_statuses = [
        _evaluate_gate_status(
            gate=g,
            snapshots=snaps_by_gate.get(g.id, []),
            active_allocations=alloc_map.get(g.id, 0),
            is_eligible=elig_map.get(g.id, True),
            now_utc=now_utc,
            stale_threshold_mins=settings.gateflow_stale_telemetry_mins,
        )
        for g in gates
    ]

    created_alerts = _sync_alerts_for_venue(db, venue, gate_statuses, now_utc)
    db.commit()
    for al in created_alerts:
        realtime_service.sync_emit_event(
            event_type="gate.alert_created",
            venue_id=venue.id,
            entity_id=al.id,
            entity_type="alert",
            source="gateflow",
            ws_payload={
                "alert_id": al.id,
                "venue_id": al.venue_id,
                "gate_id": al.gate_id,
                "alert_type": al.alert_type,
                "title": al.title,
                "severity": al.severity,
            },
        )

    alerts = list(
        db.scalars(
            select(CongestionAlert)
            .where(CongestionAlert.venue_id == venue_id, CongestionAlert.is_active.is_(True))
            .order_by(CongestionAlert.created_at.desc(), CongestionAlert.id.asc())
        )
    )

    gate_name_map = {g.id: g.short_name for g in gates}
    dist = {"low": 0, "moderate": 0, "high": 0, "critical": 0, "unavailable": 0}
    open_waits: list[float] = []
    open_count = 0
    closed_count = 0
    stale_count = 0
    total_waiting = 0

    for gs in gate_statuses:
        dist[gs.congestion_level] = dist.get(gs.congestion_level, 0) + 1
        total_waiting += gs.effective_queue_length
        if gs.is_available and gs.estimated_wait_minutes is not None:
            open_count += 1
            open_waits.append(gs.estimated_wait_minutes)
        else:
            closed_count += 1
        if gs.is_stale:
            stale_count += 1

    avg_wait = round(sum(open_waits) / len(open_waits), 1) if open_waits else None
    gate_statuses.sort(
        key=lambda g: (
            0 if g.is_available else 1,
            g.estimated_wait_minutes if g.estimated_wait_minutes is not None else 9999.0,
        )
    )

    recent_snapshots = [
        GateSnapshotPointSchema(
            gate_id=s.gate_id,
            gate_name=gate_name_map.get(s.gate_id, s.gate_id),
            queue_length=s.queue_length,
            estimated_wait_minutes=s.estimated_wait_minutes,
            processing_rate_per_min=s.processing_rate_per_min,
            arrival_rate_per_min=round(float(s.arrival_rate_per_min), 2),
            active_counters=s.active_counters,
            telemetry_source=s.telemetry_source,
            recorded_at=_as_utc(s.recorded_at),
        )
        for s in snapshots[-30:]
    ]

    response = VenueGateFlowResponse(
        venue_id=venue.id,
        venue_name=venue.name,
        evaluated_at=now_utc,
        stale_threshold_minutes=settings.gateflow_stale_telemetry_mins,
        allocation_ttl_minutes=settings.gateflow_allocation_ttl_mins,
        summary=GateFlowSummarySchema(
            total_waiting=total_waiting,
            average_wait_minutes=avg_wait,
            open_gates_count=open_count,
            closed_gates_count=closed_count,
            stale_gates_count=stale_count,
            active_alerts_count=len(alerts),
            congestion_distribution=dist,
        ),
        gates=gate_statuses,
        alerts=[
            CongestionAlertDetailSchema(
                id=a.id,
                venue_id=a.venue_id,
                gate_id=a.gate_id,
                alert_type=a.alert_type,
                title=a.title,
                severity=a.severity,
                detail=a.detail,
                timestamp_label=a.timestamp_label,
                is_active=a.is_active,
                is_acknowledged=a.is_acknowledged,
                acknowledged_at=_as_utc(a.acknowledged_at) if a.acknowledged_at else None,
                acknowledged_by=a.acknowledged_by,
                created_at=_as_utc(a.created_at),
                is_demo=a.is_demo,
            )
            for a in alerts
        ],
        suggestions=_build_admin_suggestions(gate_statuses),
        recent_snapshots=recent_snapshots,
        telemetry_notice=(
            "Simulated demonstration telemetry and deterministic queue equations (not live physical sensors or ML)."
        ),
    )
    if is_public_cacheable:
        redis_service.sync_set_json(
            cache_key,
            response.model_dump(mode="json"),
            settings.redis_gateflow_cache_ttl_seconds,
        )
    return response


def get_gate_forecast(db: Session, venue_id: str, gate_id: str) -> GateForecastResponse:
    _get_venue_or_404(db, venue_id)
    gate = _get_gate_for_venue_or_error(db, venue_id, gate_id)
    flow = get_venue_gateflow(db, venue_id)
    gate_status = next(g for g in flow.gates if g.id == gate.id)

    gate_snaps = [s for s in flow.recent_snapshots if s.gate_id == gate.id]
    gate_alerts = [a for a in flow.alerts if a.gate_id == gate.id]

    return GateForecastResponse(
        venue_id=venue_id,
        gate=gate_status,
        snapshots=gate_snaps,
        alerts=gate_alerts,
        is_ml_model=False,
        telemetry_notice=flow.telemetry_notice,
    )


def recommend_gate(
    db: Session,
    venue_id: str,
    payload: GateRecommendationRequest,
    actor: AuthenticatedUser | None = None,
) -> GateRecommendationResponse:
    settings = get_settings()
    _get_venue_or_404(db, venue_id)
    now_utc = _utc_now()

    resolved_ticket = _resolve_ticket_for_gateflow(db, venue_id, payload.ticket_id, actor)
    resolved_ticket_id = resolved_ticket.id if resolved_ticket else None
    effective_require_accessible = bool(
        payload.require_accessible or (resolved_ticket and resolved_ticket.requires_accessible)
    )

    if payload.user_id is not None:
        user = db.scalar(select(User).where(User.id == payload.user_id))
        is_exploring_visitor = bool(
            actor and actor.role == "visitor" and actor.user_id == payload.user_id
        )
        if user is None or (not is_exploring_visitor and user.venue_id != venue_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Visitor profile does not belong to the selected venue.",
            )

    # Lock venue entrance gates inside transaction when reserving redistribution capacity
    gates_stmt = (
        select(EntranceGate)
        .where(EntranceGate.venue_id == venue_id)
        .order_by(EntranceGate.id.asc())
    )
    if payload.reserve_allocation:
        gates_stmt = gates_stmt.with_for_update()

    gates = list(db.scalars(gates_stmt))
    _prune_expired_allocations(db, venue_id, now_utc)
    alloc_map = _active_allocations_map(db, venue_id, now_utc)

    elig_map: dict[str, bool] = {}
    if resolved_ticket_id:
        elig_rows = list(
            db.scalars(
                select(TicketGateEligibility).where(
                    TicketGateEligibility.venue_id == venue_id,
                    TicketGateEligibility.ticket_id == resolved_ticket_id,
                )
            )
        )
        elig_map = {row.gate_id: row.is_eligible for row in elig_rows}

    snapshots = list(
        db.scalars(
            select(GateQueueSnapshot)
            .where(GateQueueSnapshot.venue_id == venue_id)
            .order_by(GateQueueSnapshot.recorded_at.asc(), GateQueueSnapshot.id.asc())
        )
    )
    snaps_by_gate: dict[str, list[GateQueueSnapshot]] = {}
    for snap in snapshots:
        snaps_by_gate.setdefault(snap.gate_id, []).append(snap)

    candidates: list[GateRecommendationCandidateSchema] = []
    excluded: list[GateExclusionReasonSchema] = []
    open_waits_for_baseline: list[float] = []

    for gate in gates:
        is_eligible = elig_map.get(gate.id, True)
        status_obj = _evaluate_gate_status(
            gate=gate,
            snapshots=snaps_by_gate.get(gate.id, []),
            active_allocations=alloc_map.get(gate.id, 0),
            is_eligible=is_eligible,
            now_utc=now_utc,
            stale_threshold_mins=settings.gateflow_stale_telemetry_mins,
        )

        if status_obj.is_available and status_obj.estimated_wait_minutes is not None:
            open_waits_for_baseline.append(status_obj.estimated_wait_minutes)

        # Hard eligibility filters before ranking
        if gate.operating_status in ("Closed", "Restricted"):
            excluded.append(
                GateExclusionReasonSchema(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    reason_code="gate_closed",
                    reason="This entrance is temporarily unavailable.",
                )
            )
            continue
        if not is_eligible:
            excluded.append(
                GateExclusionReasonSchema(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    reason_code="ticket_ineligible",
                    reason="Your ticket is not valid for this gate.",
                )
            )
            continue
        if not status_obj.is_available or status_obj.estimated_wait_minutes is None:
            excluded.append(
                GateExclusionReasonSchema(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    reason_code="zero_capacity",
                    reason="This entrance has no active processing counters right now.",
                )
            )
            continue
        if effective_require_accessible and not gate.is_accessible:
            excluded.append(
                GateExclusionReasonSchema(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    reason_code="not_accessible",
                    reason="Does not offer step-free accessible entry.",
                )
            )
            continue
        if status_obj.is_stale:
            excluded.append(
                GateExclusionReasonSchema(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    reason_code="stale_telemetry",
                    reason=f"Telemetry is stale ({status_obj.telemetry_age_minutes:.0f} mins old).",
                )
            )
            continue
        if status_obj.effective_queue_length + payload.party_size > gate.queue_capacity:
            excluded.append(
                GateExclusionReasonSchema(
                    gate_id=gate.id,
                    gate_name=gate.name,
                    reason_code="capacity_exceeded",
                    reason="Gate has reached safe redistribution capacity.",
                )
            )
            continue

        f15 = next((f for f in status_obj.forecasts if f.horizon_minutes == 15), None)
        pred_15_wait = (
            f15.predicted_wait_minutes
            if f15 and f15.predicted_wait_minutes is not None
            else status_obj.estimated_wait_minutes
        )
        score = compute_gate_score(
            estimated_wait=status_obj.estimated_wait_minutes,
            walk_time_mins=status_obj.walk_time_mins,
            predicted_15m_wait=pred_15_wait,
            effective_queue=status_obj.effective_queue_length,
            queue_capacity=status_obj.queue_capacity,
        )
        total_entry = round(status_obj.estimated_wait_minutes + status_obj.walk_time_mins, 1)
        candidates.append(
            GateRecommendationCandidateSchema(
                gate=status_obj,
                estimated_total_entry_mins=total_entry,
                score=score,
            )
        )

    candidates.sort(key=lambda c: (c.score.total_score, c.estimated_total_entry_mins))

    if not candidates:
        db.rollback()
        any_stale = any(e.reason_code == "stale_telemetry" for e in excluded)
        return GateRecommendationResponse(
            venue_id=venue_id,
            ticket_id=resolved_ticket_id,
            require_accessible=effective_require_accessible,
            party_size=payload.party_size,
            has_recommendation=False,
            recommended_gate=None,
            alternative_gates=[],
            excluded_gates=excluded,
            estimated_total_entry_mins=None,
            potential_time_savings_mins=0,
            headline="We couldn't find a suitable entrance. Please contact venue staff.",
            explanation=(
                "No open, eligible entrance met your requirements and safe capacity thresholds right now."
            ),
            staff_guidance=(
                "Please speak with venue staff at the nearest hospitality desk for manual assistance."
            ),
            data_freshness="stale" if any_stale else "fresh",
            confidence="unavailable",
            allocation_expires_at=None,
            weights_used=DEFAULT_WEIGHTS.as_dict(),
        )

    best = candidates[0]
    alternatives = candidates[1:]
    baseline_wait = max(open_waits_for_baseline) if open_waits_for_baseline else 0.0
    best_wait = best.gate.estimated_wait_minutes or 0.0
    savings = max(0, round(baseline_wait - best_wait))

    allocation_expires_at: datetime | None = None
    if payload.reserve_allocation:
        allocation_expires_at = now_utc + timedelta(
            minutes=settings.gateflow_allocation_ttl_mins
        )
        db.add(
            GateRedistributionAllocation(
                venue_id=venue_id,
                gate_id=best.gate.id,
                user_id=payload.user_id,
                ticket_id=resolved_ticket_id,
                allocated_visitors=payload.party_size,
                expires_at=allocation_expires_at,
                is_demo=True,
            )
        )
        db.commit()
    else:
        db.rollback()

    headline = f"{best.gate.short_name} looks like your quickest entrance."
    if savings >= 2:
        explanation = (
            f"You could save around {savings} minutes by using this entrance "
            f"(est. {best.gate.wait_display} wait + {best.gate.walk_time_mins} min walk)."
        )
    else:
        explanation = (
            f"Estimated {best.gate.wait_display} wait with {best.gate.open_counters} open counters "
            f"and {best.gate.walk_time_mins} min walk."
        )

    resp = GateRecommendationResponse(
        venue_id=venue_id,
        ticket_id=resolved_ticket_id,
        require_accessible=effective_require_accessible,
        party_size=payload.party_size,
        has_recommendation=True,
        recommended_gate=best,
        alternative_gates=alternatives,
        excluded_gates=excluded,
        estimated_total_entry_mins=best.estimated_total_entry_mins,
        potential_time_savings_mins=savings,
        headline=headline,
        explanation=explanation,
        data_freshness=best.gate.freshness_status,
        confidence=best.gate.forecast_confidence,
        allocation_expires_at=allocation_expires_at,
        weights_used=DEFAULT_WEIGHTS.as_dict(),
    )
    realtime_service.sync_emit_event(
        event_type="gate.recommendation_issued",
        venue_id=venue_id,
        entity_id=best.gate.id,
        entity_type="gate",
        source="gateflow_recommendation",
        ws_payload={},
        mongo_metadata={
            "recommended_gate_id": best.gate.id,
            "party_size": payload.party_size,
            "require_accessible": effective_require_accessible,
            "estimated_total_entry_mins": best.estimated_total_entry_mins,
            "potential_time_savings_mins": savings,
            "reserved_allocation": bool(payload.reserve_allocation),
        },
        broadcast_ws=False,
    )
    return resp


def list_congestion_alerts(
    db: Session,
    venue_id: str,
    include_resolved: bool = False,
) -> list[CongestionAlertDetailSchema]:
    _get_venue_or_404(db, venue_id)
    stmt = select(CongestionAlert).where(CongestionAlert.venue_id == venue_id)
    if not include_resolved:
        stmt = stmt.where(CongestionAlert.is_active.is_(True))
    alerts = list(db.scalars(stmt.order_by(CongestionAlert.created_at.desc(), CongestionAlert.id.asc())))
    return [
        CongestionAlertDetailSchema(
            id=a.id,
            venue_id=a.venue_id,
            gate_id=a.gate_id,
            alert_type=a.alert_type,
            title=a.title,
            severity=a.severity,
            detail=a.detail,
            timestamp_label=a.timestamp_label,
            is_active=a.is_active,
            is_acknowledged=a.is_acknowledged,
            acknowledged_at=_as_utc(a.acknowledged_at) if a.acknowledged_at else None,
            acknowledged_by=a.acknowledged_by,
            created_at=_as_utc(a.created_at),
            is_demo=a.is_demo,
        )
        for a in alerts
    ]


def update_admin_gate(
    db: Session,
    gate_id: str,
    payload: AdminGateUpdateRequest,
    actor: AuthenticatedUser,
) -> VenueGateFlowResponse:
    gate = db.scalar(select(EntranceGate).where(EntranceGate.id == gate_id))
    if gate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entrance gate '{gate_id}' was not found.",
        )
    if gate.venue_id != actor.venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-venue gate management is not permitted.",
        )

    now_utc = _utc_now()

    if payload.queue_capacity is not None:
        gate.queue_capacity = payload.queue_capacity
    if payload.open_counters is not None:
        if payload.open_counters > gate.total_counters:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Open counters cannot exceed total counters ({gate.total_counters}).",
            )
        gate.open_counters = payload.open_counters
    if payload.processing_rate_per_counter is not None:
        gate.processing_rate_per_counter = payload.processing_rate_per_counter
    if payload.estimated_arrival_rate is not None:
        gate.estimated_arrival_rate = payload.estimated_arrival_rate
    if payload.queue_length is not None:
        gate.queue_length = payload.queue_length
    if payload.operating_status is not None:
        gate.operating_status = payload.operating_status
        if payload.operating_status == "Optimal" and gate.open_counters == 0:
            gate.open_counters = min(2, gate.total_counters)

    _sync_gate_derived_columns(gate)
    if payload.mark_telemetry_fresh:
        gate.last_telemetry_at = now_utc
    gate.telemetry_source = f"admin_demo_{actor.actor_id}"
    gate.updated_at = now_utc

    _record_gate_snapshot(db, gate, now_utc)
    db.commit()
    redis_service.sync_invalidate_venue_caches(gate.venue_id)
    gateflow = get_venue_gateflow(db, gate.venue_id)
    updated_gate_status = next((g for g in gateflow.gates if g.id == gate.id), None)
    realtime_service.sync_emit_event(
        event_type="gate.telemetry_updated",
        venue_id=gate.venue_id,
        entity_id=gate.id,
        entity_type="gate",
        source=gate.telemetry_source,
        invalidate_caches=True,
        ws_payload={
            "venue_id": gate.venue_id,
            "gate_id": gate.id,
            "operating_status": gate.operating_status,
            "queue_length": gate.queue_length,
            "open_counters": gate.open_counters,
            "congestion_level": updated_gate_status.congestion_level if updated_gate_status else None,
            "estimated_wait_minutes": updated_gate_status.estimated_wait_minutes if updated_gate_status else None,
            "total_waiting": gateflow.summary.total_waiting,
        },
    )
    if updated_gate_status is not None:
        realtime_service.sync_emit_event(
            event_type="gate.congestion_changed",
            venue_id=gate.venue_id,
            entity_id=gate.id,
            entity_type="gate",
            source="gateflow_admin",
            ws_payload={
                "venue_id": gate.venue_id,
                "gate_id": gate.id,
                "congestion_level": updated_gate_status.congestion_level,
                "congestion_label": updated_gate_status.friendly_congestion_label,
                "estimated_wait_minutes": updated_gate_status.estimated_wait_minutes,
            },
        )
    return gateflow


def acknowledge_alert(
    db: Session,
    alert_id: str,
    actor: AuthenticatedUser,
) -> CongestionAlertDetailSchema:
    alert = db.scalar(select(CongestionAlert).where(CongestionAlert.id == alert_id))
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Congestion alert '{alert_id}' was not found.",
        )
    if alert.venue_id != actor.venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-venue alert acknowledgement is not permitted.",
        )
    now_utc = _utc_now()
    alert.is_acknowledged = True
    alert.acknowledged_at = now_utc
    alert.acknowledged_by = actor.actor_id
    db.commit()
    db.refresh(alert)
    redis_service.sync_invalidate_venue_caches(alert.venue_id)
    realtime_service.sync_emit_event(
        event_type="gate.congestion_changed",
        venue_id=alert.venue_id,
        entity_id=alert.id,
        entity_type="alert",
        source="gateflow_admin",
        invalidate_caches=True,
        ws_payload={
            "venue_id": alert.venue_id,
            "alert_id": alert.id,
            "acknowledged": True,
        },
    )
    return CongestionAlertDetailSchema(
        id=alert.id,
        venue_id=alert.venue_id,
        gate_id=alert.gate_id,
        alert_type=alert.alert_type,
        title=alert.title,
        severity=alert.severity,
        detail=alert.detail,
        timestamp_label=alert.timestamp_label,
        is_active=alert.is_active,
        is_acknowledged=alert.is_acknowledged,
        acknowledged_at=_as_utc(alert.acknowledged_at) if alert.acknowledged_at else None,
        acknowledged_by=alert.acknowledged_by,
        created_at=_as_utc(alert.created_at),
        is_demo=alert.is_demo,
    )


def simulate_venue_queues(
    db: Session,
    venue_id: str,
    payload: SimulateQueuesRequest,
    actor: AuthenticatedUser,
) -> SimulateQueuesResponse:
    _get_venue_or_404(db, venue_id)
    if venue_id != actor.venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-venue queue simulation is not permitted.",
        )
    now_utc = _utc_now()
    gates = list(
        db.scalars(
            select(EntranceGate)
            .where(EntranceGate.venue_id == venue_id)
            .order_by(EntranceGate.id.asc())
        )
    )
    if not gates:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No gates found for venue '{venue_id}'.",
        )

    gate_map = {g.id: g for g in gates}
    message = "Simulation updated."

    if payload.action == "reset":
        seed_entry = next((e for e in SEED_VENUES if e["venue"]["id"] == venue_id), None)
        if seed_entry is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seed baseline missing.")
        for sg in seed_entry["gates"]:
            gate = gate_map.get(sg["id"])
            if gate is None:
                continue
            open_cnt = max(0, int(sg["open_counters"]))
            total_rate = float(sg["processing_rate_per_min"])
            gate.operating_status = sg["operating_status"]
            gate.queue_length = sg["queue_length"]
            gate.wait_minutes = sg["wait_minutes"]
            gate.processing_rate_per_min = sg["processing_rate_per_min"]
            gate.processing_rate_per_counter = round(total_rate / open_cnt, 2) if open_cnt > 0 else 6.0
            gate.estimated_arrival_rate = round(
                total_rate * (1.18 if sg["operating_status"] in ("High Load", "Busy") else 0.72),
                2,
            )
            gate.open_counters = open_cnt
            gate.telemetry_source = "simulated_demo_reset"
            gate.last_telemetry_at = now_utc
            gate.updated_at = now_utc
            _record_gate_snapshot(db, gate, now_utc)
        db.execute(
            delete(GateRedistributionAllocation).where(
                GateRedistributionAllocation.venue_id == venue_id
            )
        )
        message = f"Reset simulated GateFlow telemetry for {seed_entry['venue']['name']}."

    elif payload.action == "adjust_gate":
        if not payload.gate_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="gate_id is required.")
        gate = _get_gate_for_venue_or_error(db, venue_id, payload.gate_id)
        if payload.open_counters is not None:
            if payload.open_counters > gate.total_counters:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Open counters cannot exceed {gate.total_counters}.",
                )
            gate.open_counters = payload.open_counters
        if payload.processing_rate_per_counter is not None:
            gate.processing_rate_per_counter = payload.processing_rate_per_counter
        if payload.arrival_rate_per_min is not None:
            gate.estimated_arrival_rate = payload.arrival_rate_per_min
        if payload.queue_length is not None:
            gate.queue_length = payload.queue_length
        elif payload.queue_delta is not None:
            gate.queue_length = max(0, gate.queue_length + payload.queue_delta)
        if payload.operating_status is not None:
            gate.operating_status = payload.operating_status
        _sync_gate_derived_columns(gate)
        gate.last_telemetry_at = now_utc
        gate.telemetry_source = f"simulated_demo_{actor.actor_id}"
        gate.updated_at = now_utc
        _record_gate_snapshot(db, gate, now_utc)
        message = f"Updated simulated telemetry for {gate.short_name}."

    elif payload.action == "crowd_surge":
        target = (
            _get_gate_for_venue_or_error(db, venue_id, payload.gate_id)
            if payload.gate_id
            else max(gates, key=lambda g: g.queue_length)
        )
        if target.operating_status in ("Closed", "Restricted"):
            target.operating_status = "Busy"
            if target.open_counters == 0:
                target.open_counters = min(2, target.total_counters)
        target.queue_length = min(target.queue_capacity + 80, target.queue_length + payload.surge_guests)
        target.estimated_arrival_rate = round(target.estimated_arrival_rate + 8.0, 2)
        _sync_gate_derived_columns(target)
        target.last_telemetry_at = now_utc
        target.telemetry_source = "simulated_crowd_surge"
        target.updated_at = now_utc
        _record_gate_snapshot(db, target, now_utc)
        message = f"Simulated +{payload.surge_guests} arrival surge at {target.short_name}."

    elif payload.action == "redistribute":
        open_gates = [g for g in gates if g.operating_status not in ("Closed", "Restricted")]
        if len(open_gates) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least two open gates are needed to simulate crowd redistribution.",
            )
        source = (
            _get_gate_for_venue_or_error(db, venue_id, payload.gate_id)
            if payload.gate_id
            else max(open_gates, key=lambda g: g.queue_length)
        )
        dest = (
            _get_gate_for_venue_or_error(db, venue_id, payload.target_gate_id)
            if payload.target_gate_id
            else min((g for g in open_gates if g.id != source.id), key=lambda g: g.queue_length)
        )
        moved = min(payload.shift_guests, source.queue_length)
        source.queue_length -= moved
        dest.queue_length += moved
        for g in (source, dest):
            _sync_gate_derived_columns(g)
            g.last_telemetry_at = now_utc
            g.telemetry_source = "simulated_redistribution"
            g.updated_at = now_utc
            _record_gate_snapshot(db, g, now_utc)
        message = f"Simulated redirecting {moved} guests from {source.short_name} to {dest.short_name}."

    elif payload.action == "stale_telemetry":
        target = (
            _get_gate_for_venue_or_error(db, venue_id, payload.gate_id)
            if payload.gate_id
            else gates[0]
        )
        target.last_telemetry_at = now_utc - timedelta(minutes=25)
        target.telemetry_source = "simulated_stale_sensor"
        target.updated_at = now_utc
        message = f"Simulated delayed telemetry (25m old) on {target.short_name}."

    db.commit()
    redis_service.sync_invalidate_venue_caches(venue_id)
    gateflow = get_venue_gateflow(db, venue_id)
    realtime_service.sync_emit_event(
        event_type="gate.telemetry_updated",
        venue_id=venue_id,
        entity_id=venue_id,
        entity_type="venue",
        source="gateflow_simulation",
        invalidate_caches=True,
        ws_payload={
            "venue_id": venue_id,
            "action": payload.action,
            "total_waiting": gateflow.summary.total_waiting,
            "average_wait_minutes": gateflow.summary.average_wait_minutes,
            "open_gates_count": gateflow.summary.open_gates_count,
        },
    )
    return SimulateQueuesResponse(
        venue_id=venue_id,
        action=payload.action,
        message=message,
        gateflow=gateflow,
    )


def run_simulated_telemetry_tick(
    db: Session,
    venue_ids: list[str] | None = None,
    now_utc: datetime | None = None,
    force: bool = False,
    rng_seed: int | None = None,
) -> int:
    """Advance simulated GateFlow queue telemetry across venues in dev/demo mode.

    Skips gates intentionally marked stale via admin stale-telemetry simulation
    ('simulated_stale_sensor') so manual stale-handling tests remain intact.
    """
    settings = get_settings()
    if not force:
        if (
            settings.environment.lower() not in {"development", "dev", "test", "local"}
            or not settings.enable_demo_mutations
        ):
            return 0

    ts = now_utc or _utc_now()
    rng = random.Random(rng_seed) if rng_seed is not None else random.Random()

    stmt = select(EntranceGate).order_by(EntranceGate.venue_id.asc(), EntranceGate.id.asc())
    if venue_ids:
        stmt = stmt.where(EntranceGate.venue_id.in_(venue_ids))
    gates = list(db.scalars(stmt))
    if not gates:
        return 0

    updated_count = 0
    touched_venues: set[str] = set()

    for gate in gates:
        # Preserve explicit admin stale-sensor simulation until admin resets/updates
        if gate.telemetry_source == "simulated_stale_sensor":
            continue

        if gate.operating_status in ("Closed", "Restricted") or gate.open_counters <= 0:
            gate.queue_length = 0
            gate.wait_minutes = 0
            gate.processing_rate_per_min = 0
            gate.last_telemetry_at = ts
            gate.updated_at = ts
            gate.telemetry_source = "simulated_demo_auto"
            _record_gate_snapshot(db, gate, ts)
            updated_count += 1
            touched_venues.add(gate.venue_id)
            continue

        capacity = calculate_processing_capacity(
            gate.open_counters,
            gate.processing_rate_per_counter,
            gate.operating_status,
        )
        # Keep arrival rates realistically bounded around current gate capacity
        min_arrival = max(2.0, round(capacity * 0.35, 2))
        max_arrival = max(min_arrival + 2.0, round(capacity * 1.38, 2))
        drift = rng.uniform(-0.10, 0.10) * capacity
        # Gentle mean-reversion toward initial equilibrium so queues remain plausible
        target_arrival = max(min_arrival, min(max_arrival, float(gate.estimated_arrival_rate) + drift))
        if gate.queue_length > gate.queue_capacity * 0.78 and target_arrival > capacity:
            target_arrival = round(capacity * rng.uniform(0.75, 0.95), 2)
        elif gate.queue_length < 15 and target_arrival < capacity * 0.65:
            target_arrival = round(capacity * rng.uniform(0.70, 0.92), 2)

        gate.estimated_arrival_rate = round(target_arrival, 2)

        net_flow = round(gate.estimated_arrival_rate - capacity)
        jitter = rng.randint(-3, 3)
        max_safe_q = max(25, int(gate.queue_capacity * 0.92))
        next_q = max(4, min(max_safe_q, gate.queue_length + net_flow + jitter))
        gate.queue_length = next_q

        _sync_gate_derived_columns(gate)
        gate.last_telemetry_at = ts
        gate.updated_at = ts
        gate.telemetry_source = "simulated_demo_auto"
        _record_gate_snapshot(db, gate, ts)
        updated_count += 1
        touched_venues.add(gate.venue_id)

    # Prune old snapshots per gate beyond latest 40 to keep dev DB tidy
    for gate in gates:
        if gate.telemetry_source == "simulated_stale_sensor":
            continue
        old_ids = list(
            db.scalars(
                select(GateQueueSnapshot.id)
                .where(GateQueueSnapshot.gate_id == gate.id)
                .order_by(GateQueueSnapshot.recorded_at.desc(), GateQueueSnapshot.id.desc())
                .offset(40)
            )
        )
        if old_ids:
            db.execute(delete(GateQueueSnapshot).where(GateQueueSnapshot.id.in_(old_ids)))

    for vid in touched_venues:
        _prune_expired_allocations(db, vid, ts)

    db.commit()
    for vid in sorted(touched_venues):
        redis_service.sync_invalidate_venue_caches(vid)
        gf = get_venue_gateflow(db, vid)
        realtime_service.sync_emit_event(
            event_type="gate.telemetry_updated",
            venue_id=vid,
            entity_id=vid,
            entity_type="venue",
            source="simulated_demo_auto",
            invalidate_caches=True,
            ws_payload={
                "venue_id": vid,
                "action": "auto_tick",
                "total_waiting": gf.summary.total_waiting,
                "average_wait_minutes": gf.summary.average_wait_minutes,
                "open_gates_count": gf.summary.open_gates_count,
                "active_alerts_count": gf.summary.active_alerts_count,
            },
        )
    return updated_count
