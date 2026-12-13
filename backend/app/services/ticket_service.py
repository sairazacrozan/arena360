"""Digital ticket management, opaque QR generation, and concurrency-safe ticket validation."""
from datetime import datetime, timedelta, timezone
import io
import uuid
from fastapi import HTTPException, status
import segno
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    EntranceGate,
    Ticket,
    TicketGateEligibility,
    TicketValidationLog,
    Venue,
)
from app.schemas.tickets import (
    DemoPassRequest,
    GateThroughputBucketSchema,
    GateThroughputGateSchema,
    GateThroughputResponse,
    TicketDetailSchema,
    TicketQrResponse,
    TicketValidateRequest,
    TicketValidateResponse,
    TicketValidationLogSchema,
)
from app.security import LOCAL_DEV_ENVIRONMENTS, AuthenticatedUser, generate_opaque_token
from app.services import realtime_service, redis_service

IST = timezone(timedelta(hours=5, minutes=30))


def evaluate_ticket_validity(
    ticket: Ticket,
    now_utc: datetime | None = None,
) -> tuple[bool, str, str | None]:
    """Return (is_currently_valid, validity_status, reason) for any venue pass tier."""
    now = now_utc or _utc_now()
    entry_status = (ticket.entry_status or "").strip().lower()
    status_text = (ticket.status or "").strip().lower()

    if entry_status == "revoked" or "revoked" in status_text or "cancelled" in status_text:
        return False, "revoked", "This pass has been revoked."
    if entry_status == "expired" or "expired" in status_text:
        return False, "expired", "This pass has expired."
    if ticket.valid_until is not None and _as_utc(ticket.valid_until) <= now:
        return False, "expired", "This pass has expired."
    if ticket.valid_from is not None and _as_utc(ticket.valid_from) > now:
        return False, "not_yet_valid", "This pass is not active yet."
    if entry_status not in ("unused", "used"):
        return False, "revoked", "This pass is not eligible for venue access."
    return True, "valid", None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _serialize_ticket(db: Session, ticket: Ticket) -> TicketDetailSchema:
    venue = db.scalar(select(Venue).where(Venue.id == ticket.venue_id))
    gates = {
        g.id: g
        for g in db.scalars(
            select(EntranceGate)
            .where(EntranceGate.venue_id == ticket.venue_id)
            .order_by(EntranceGate.id.asc())
        )
    }
    elig_rows = list(
        db.scalars(
            select(TicketGateEligibility).where(
                TicketGateEligibility.venue_id == ticket.venue_id,
                TicketGateEligibility.ticket_id == ticket.id,
            )
        )
    )
    elig_map = {row.gate_id: row.is_eligible for row in elig_rows}

    permitted_ids: list[str] = []
    permitted_names: list[str] = []
    for gid, gate in gates.items():
        if elig_map.get(gid, True):
            permitted_ids.append(gid)
            permitted_names.append(gate.short_name)

    is_valid_now, validity_status, eligibility_reason = evaluate_ticket_validity(ticket)

    return TicketDetailSchema(
        id=ticket.id,
        venue_id=ticket.venue_id,
        venue_name=venue.name if venue else ticket.venue_id,
        user_id=ticket.user_id,
        pass_code=ticket.pass_code,
        qr_token=ticket.qr_token,
        title=ticket.title,
        subtitle=ticket.subtitle,
        tier=ticket.tier,
        holder_name=ticket.holder_name,
        valid_zone=ticket.valid_zone,
        date_display=ticket.date_display,
        location_meta=ticket.location_meta,
        status=ticket.status,
        requires_accessible=ticket.requires_accessible,
        valid_from=_as_utc(ticket.valid_from) if ticket.valid_from else None,
        valid_until=_as_utc(ticket.valid_until) if ticket.valid_until else None,
        entry_status=ticket.entry_status,
        is_currently_valid=is_valid_now,
        validity_status=validity_status,
        eligibility_reason=eligibility_reason,
        validated_at=_as_utc(ticket.validated_at) if ticket.validated_at else None,
        validated_gate_id=ticket.validated_gate_id,
        permitted_gate_ids=permitted_ids,
        permitted_gate_names=permitted_names,
        is_demo=ticket.is_demo,
    )


def _assert_ticket_view_access(ticket: Ticket, actor: AuthenticatedUser) -> None:
    if actor.role == "visitor":
        if ticket.user_id != actor.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you may only view your own passes.",
            )
    elif actor.role in ("gate_staff", "admin"):
        if ticket.venue_id != actor.venue_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-venue ticket access is not permitted.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role cannot access visitor passes.",
        )


def list_tickets_for_actor(
    db: Session,
    actor: AuthenticatedUser,
    venue_id: str | None = None,
) -> list[TicketDetailSchema]:
    stmt = select(Ticket)
    if actor.role == "visitor":
        stmt = stmt.where(Ticket.user_id == actor.user_id)
        if venue_id:
            stmt = stmt.where(Ticket.venue_id == venue_id)
    elif actor.role in ("gate_staff", "admin"):
        if venue_id and venue_id != actor.venue_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-venue ticket listing is not permitted.",
            )
        stmt = stmt.where(Ticket.venue_id == actor.venue_id)
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role cannot list passes.",
        )

    tickets = list(db.scalars(stmt.order_by(Ticket.created_at.desc(), Ticket.id.asc())))
    return [_serialize_ticket(db, t) for t in tickets]


def issue_demo_pass_for_visitor(
    db: Session,
    payload: DemoPassRequest,
    actor: AuthenticatedUser,
    client_ip: str = "unknown",
) -> tuple[TicketDetailSchema, bool]:
    settings = get_settings()
    if settings.environment.lower() not in LOCAL_DEV_ENVIRONMENTS or not settings.enable_demo_mutations:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demonstration venue passes are only available in enabled local development mode.",
        )

    if actor.role != "visitor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only visitor accounts can request multi-venue demonstration passes.",
        )

    venue = db.scalar(select(Venue).where(Venue.id == payload.venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{payload.venue_id}' was not found.",
        )

    allowed, _remaining, retry_after = redis_service.sync_check_ticket_issuance_limit(
        actor.user_id, client_ip
    )
    if not allowed:
        realtime_service.sync_emit_event(
            event_type="ticket.issuance_rate_limited",
            venue_id=venue.id,
            entity_id=actor.user_id,
            entity_type="ticket_issuance",
            source="ticket_anti_abuse",
            ws_payload={},
            mongo_metadata={
                "venue_id": venue.id,
                "actor_id": actor.actor_id,
                "retry_after_seconds": retry_after,
                "reason": "issuance_rate_limit_exceeded",
            },
            broadcast_ws=False,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"You have requested several passes in a short period. "
                f"Please wait {retry_after} seconds before requesting another demonstration pass."
            ),
            headers={"Retry-After": str(retry_after)},
        )

    now_utc = _utc_now()
    existing_candidates = list(
        db.scalars(
            select(Ticket)
            .where(
                Ticket.user_id == actor.user_id,
                Ticket.venue_id == venue.id,
            )
            .order_by(Ticket.created_at.desc(), Ticket.id.asc())
            .with_for_update()
        )
    )
    existing = next(
        (t for t in existing_candidates if evaluate_ticket_validity(t, now_utc)[0]),
        None,
    )
    if existing is not None:
        realtime_service.sync_emit_event(
            event_type="ticket.duplicate_issuance_blocked",
            venue_id=venue.id,
            entity_id=existing.id,
            entity_type="ticket_issuance",
            source="ticket_anti_abuse",
            ws_payload={},
            mongo_metadata={
                "venue_id": venue.id,
                "ticket_id": existing.id,
                "pass_code": existing.pass_code,
                "reason": "duplicate_active_demo_pass_prevented",
            },
            broadcast_ws=False,
        )
        return _serialize_ticket(db, existing), False

    venue_prefix = "".join(ch for ch in venue.id.upper() if ch.isalpha())[:3] or "VNU"
    ticket_id = f"tkt-demo-{uuid.uuid4().hex[:10]}"
    pass_code = f"A360-{venue_prefix}-{uuid.uuid4().hex[:5].upper()}"

    ticket = Ticket(
        id=ticket_id,
        venue_id=venue.id,
        user_id=actor.user_id,
        pass_code=pass_code,
        qr_token=generate_opaque_token(24),
        title=f"{venue.name} · Demo Visitor Pass",
        subtitle="Demonstration pass for multi-venue exploration (not a purchased ticket)",
        tier="Demo Visitor Pass",
        holder_name=actor.display_name,
        valid_zone="Standard Public Entrances & General Concourse",
        date_display=f"Demo Pass · {venue.hours_display}",
        location_meta=f"{venue.city} · {venue.type_label} · Demo Pass",
        status="Demo Pass",
        requires_accessible=bool(payload.requires_accessible),
        valid_from=now_utc - timedelta(hours=1),
        valid_until=now_utc + timedelta(hours=24),
        entry_status="unused",
        is_demo=True,
    )
    db.add(ticket)
    db.flush()

    # Copy eligibility template from the venue's primary seeded pass when available
    gates = list(
        db.scalars(
            select(EntranceGate)
            .where(EntranceGate.venue_id == venue.id)
            .order_by(EntranceGate.id.asc())
        )
    )
    template_ticket = db.scalar(
        select(Ticket)
        .where(Ticket.venue_id == venue.id, Ticket.id != ticket.id)
        .order_by(Ticket.created_at.asc(), Ticket.id.asc())
    )
    template_elig: dict[str, bool] = {}
    if template_ticket is not None:
        rows = list(
            db.scalars(
                select(TicketGateEligibility).where(
                    TicketGateEligibility.venue_id == venue.id,
                    TicketGateEligibility.ticket_id == template_ticket.id,
                )
            )
        )
        template_elig = {r.gate_id: r.is_eligible for r in rows}

    for gate in gates:
        default_eligible = gate.operating_status != "Restricted"
        db.add(
            TicketGateEligibility(
                venue_id=venue.id,
                ticket_id=ticket.id,
                gate_id=gate.id,
                is_eligible=template_elig.get(gate.id, default_eligible),
            )
        )

    db.commit()
    db.refresh(ticket)
    redis_service.sync_invalidate_venue_caches(venue.id)
    return _serialize_ticket(db, ticket), True


def get_ticket_detail(
    db: Session,
    ticket_id: str,
    actor: AuthenticatedUser,
) -> TicketDetailSchema:
    ticket = db.scalar(select(Ticket).where(Ticket.id == ticket_id))
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pass '{ticket_id}' was not found.",
        )
    _assert_ticket_view_access(ticket, actor)
    return _serialize_ticket(db, ticket)


def get_ticket_qr(
    db: Session,
    ticket_id: str,
    actor: AuthenticatedUser,
) -> TicketQrResponse:
    ticket = db.scalar(select(Ticket).where(Ticket.id == ticket_id))
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pass '{ticket_id}' was not found.",
        )
    _assert_ticket_view_access(ticket, actor)

    if not ticket.qr_token:
        ticket.qr_token = generate_opaque_token(24)
        db.commit()
        db.refresh(ticket)

    qr = segno.make(ticket.qr_token, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, scale=5, dark="#142D25", light="#FAFAF7")
    svg_markup = buf.getvalue().decode("utf-8")

    return TicketQrResponse(
        ticket_id=ticket.id,
        pass_code=ticket.pass_code,
        qr_token=ticket.qr_token,
        svg_markup=svg_markup,
        note="Encodes opaque ticket token only (contains no user credentials or personal data).",
    )


def _record_validation_log(
    db: Session,
    venue_id: str,
    gate_id: str,
    staff_user_id: str,
    submitted_ref: str,
    ticket_id: str | None,
    outcome: str,
    message: str,
    now_utc: datetime,
) -> None:
    masked_ref = submitted_ref.strip()[:48]
    db.add(
        TicketValidationLog(
            venue_id=venue_id,
            ticket_id=ticket_id,
            submitted_reference=masked_ref,
            gate_id=gate_id,
            staff_user_id=staff_user_id,
            outcome=outcome,
            message=message,
            validated_at=now_utc,
        )
    )


def validate_ticket_entry(
    db: Session,
    payload: TicketValidateRequest,
    actor: AuthenticatedUser,
) -> TicketValidateResponse:
    result = _validate_ticket_entry_core(db, payload, actor)
    sanitized_payload = {
        "ticket_id": result.ticket_id,
        "pass_code": result.pass_code,
        "gate_id": result.gate_id,
        "gate_name": result.gate_name,
        "outcome": result.outcome,
        "valid": result.valid,
        "entry_status": result.entry_status,
        "validated_at": result.validated_at.isoformat() if result.validated_at else None,
    }
    realtime_service.sync_emit_event(
        event_type="ticket.validated",
        venue_id=payload.venue_id,
        entity_id=result.ticket_id or payload.gate_id,
        entity_type="ticket",
        source="ticket_validation",
        ws_payload=sanitized_payload,
        mongo_metadata={
            **sanitized_payload,
            "staff_actor_id": actor.actor_id,
        },
        broadcast_ws=True,
    )
    return result


def _validate_ticket_entry_core(
    db: Session,
    payload: TicketValidateRequest,
    actor: AuthenticatedUser,
) -> TicketValidateResponse:
    if actor.role not in ("gate_staff", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only authorized gate staff or venue administrators can validate passes.",
        )
    if actor.venue_id != payload.venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to validate passes for this venue.",
        )

    gate = db.scalar(select(EntranceGate).where(EntranceGate.id == payload.gate_id))
    if gate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entrance gate '{payload.gate_id}' was not found.",
        )
    if gate.venue_id != payload.venue_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Gate '{payload.gate_id}' does not belong to venue '{payload.venue_id}'.",
        )

    now_utc = _utc_now()
    ref = payload.ticket_ref_or_token.strip()

    # Check gate operational status
    if gate.operating_status in ("Closed", "Restricted") or gate.open_counters <= 0:
        msg = "Please contact venue staff for assistance."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, None, "gate_unavailable", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="gate_unavailable",
            message=msg,
            gate_id=gate.id,
            gate_name=gate.name,
        )

    # Row-level lock inside transaction prevents concurrent duplicate admission
    ticket = db.scalar(
        select(Ticket)
        .where(or_(Ticket.pass_code == ref, Ticket.qr_token == ref))
        .with_for_update()
    )

    if ticket is None:
        msg = "This pass is no longer valid."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, None, "invalid_or_expired", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="invalid_or_expired",
            message=msg,
            gate_id=gate.id,
            gate_name=gate.name,
        )

    if ticket.venue_id != payload.venue_id:
        # Never leak holder PII across venues
        msg = "This pass is no longer valid."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, None, "wrong_venue", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="wrong_venue",
            message=msg,
            gate_id=gate.id,
            gate_name=gate.name,
        )

    if ticket.entry_status == "revoked" or ticket.entry_status == "expired":
        msg = "This pass is no longer valid."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, ticket.id, "invalid_or_expired", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="invalid_or_expired",
            message=msg,
            ticket_id=ticket.id,
            pass_code=ticket.pass_code,
            gate_id=gate.id,
            gate_name=gate.name,
            entry_status=ticket.entry_status,
        )

    if (ticket.valid_from and _as_utc(ticket.valid_from) > now_utc) or (
        ticket.valid_until and _as_utc(ticket.valid_until) < now_utc
    ):
        if ticket.valid_until and _as_utc(ticket.valid_until) < now_utc:
            ticket.entry_status = "expired"
        msg = "This pass is no longer valid."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, ticket.id, "invalid_or_expired", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="invalid_or_expired",
            message=msg,
            ticket_id=ticket.id,
            pass_code=ticket.pass_code,
            gate_id=gate.id,
            gate_name=gate.name,
            entry_status=ticket.entry_status,
        )

    elig = db.scalar(
        select(TicketGateEligibility).where(
            TicketGateEligibility.venue_id == payload.venue_id,
            TicketGateEligibility.ticket_id == ticket.id,
            TicketGateEligibility.gate_id == gate.id,
        )
    )
    if elig is not None and not elig.is_eligible:
        msg = "Please use an entrance permitted by your pass."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, ticket.id, "wrong_gate", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="wrong_gate",
            message=msg,
            ticket_id=ticket.id,
            pass_code=ticket.pass_code,
            gate_id=gate.id,
            gate_name=gate.name,
            entry_status=ticket.entry_status,
        )

    if ticket.entry_status == "used":
        msg = "This pass has already been used."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, ticket.id, "already_used", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="already_used",
            message=msg,
            ticket_id=ticket.id,
            pass_code=ticket.pass_code,
            gate_id=gate.id,
            gate_name=gate.name,
            entry_status="used",
            validated_at=_as_utc(ticket.validated_at) if ticket.validated_at else None,
        )

    # Atomic conditional update + row-lock prevents concurrent duplicate admission on both PostgreSQL & SQLite
    update_res = db.execute(
        update(Ticket)
        .where(Ticket.id == ticket.id, Ticket.entry_status == "unused")
        .values(
            entry_status="used",
            validated_at=now_utc,
            validated_gate_id=gate.id,
            validated_by_user_id=actor.user_id,
        )
    )
    if update_res.rowcount != 1:
        db.rollback()
        latest_ticket = db.scalar(select(Ticket).where(Ticket.id == ticket.id))
        msg = "This pass has already been used."
        _record_validation_log(
            db, payload.venue_id, gate.id, actor.user_id, ref, ticket.id, "already_used", msg, now_utc
        )
        db.commit()
        return TicketValidateResponse(
            valid=False,
            outcome="already_used",
            message=msg,
            ticket_id=ticket.id,
            pass_code=ticket.pass_code,
            gate_id=gate.id,
            gate_name=gate.name,
            entry_status=latest_ticket.entry_status if latest_ticket else "used",
            validated_at=_as_utc(latest_ticket.validated_at)
            if latest_ticket and latest_ticket.validated_at
            else None,
        )

    msg = "You're all set. Enjoy your visit!"
    _record_validation_log(
        db, payload.venue_id, gate.id, actor.user_id, ref, ticket.id, "valid", msg, now_utc
    )
    db.commit()
    db.expire(ticket)
    db.refresh(ticket)

    return TicketValidateResponse(
        valid=True,
        outcome="valid",
        message=msg,
        ticket_id=ticket.id,
        pass_code=ticket.pass_code,
        gate_id=gate.id,
        gate_name=gate.name,
        entry_status=ticket.entry_status,
        validated_at=_as_utc(ticket.validated_at) if ticket.validated_at else now_utc,
        holder_label=f"{ticket.holder_name} · {ticket.tier}",
    )


def list_ticket_validations(
    db: Session,
    venue_id: str,
    actor: AuthenticatedUser,
) -> list[TicketValidationLogSchema]:
    if actor.role not in ("admin", "gate_staff"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only venue administrators or gate staff can view validation logs.",
        )
    if actor.venue_id != venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-venue validation log access is not permitted.",
        )

    rows = list(
        db.scalars(
            select(TicketValidationLog)
            .where(TicketValidationLog.venue_id == venue_id)
            .order_by(TicketValidationLog.validated_at.desc(), TicketValidationLog.id.desc())
            .limit(50)
        )
    )
    return [TicketValidationLogSchema.model_validate(r) for r in rows]


def get_venue_ticket_throughput(
    db: Session,
    venue_id: str,
    actor: AuthenticatedUser,
) -> GateThroughputResponse:
    if actor.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only venue administrators can view gate-scan throughput metrics.",
        )
    if actor.venue_id != venue_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-venue throughput metrics access is not permitted.",
        )

    venue = db.scalar(select(Venue).where(Venue.id == venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{venue_id}' was not found.",
        )

    gates = list(
        db.scalars(
            select(EntranceGate)
            .where(EntranceGate.venue_id == venue_id)
            .order_by(EntranceGate.id.asc())
        )
    )
    gate_names = {g.id: g.short_name or g.name for g in gates}

    logs = list(
        db.scalars(
            select(TicketValidationLog)
            .where(TicketValidationLog.venue_id == venue_id)
            .order_by(TicketValidationLog.validated_at.desc(), TicketValidationLog.id.desc())
            .limit(500)
        )
    )

    total_attempts = len(logs)
    successful_admissions = sum(1 for r in logs if r.outcome == "valid")
    duplicate_attempts = sum(1 for r in logs if r.outcome == "already_used")
    expired_rejections = sum(1 for r in logs if r.outcome == "invalid_or_expired")
    wrong_gate_rejections = sum(1 for r in logs if r.outcome == "wrong_gate")
    rejected_scans = total_attempts - successful_admissions

    now_utc = _utc_now()
    window_start = now_utc - timedelta(minutes=15)
    recent_admissions = sum(
        1 for r in logs if r.outcome == "valid" and _as_utc(r.validated_at) >= window_start
    )
    admissions_per_minute = round(recent_admissions / 15.0, 2)

    # Per-gate breakdown
    per_gate_counts: dict[str, dict[str, int]] = {
        g.id: {
            "total": 0,
            "valid": 0,
            "rejected": 0,
            "duplicate": 0,
            "expired": 0,
            "wrong_gate": 0,
        }
        for g in gates
    }
    bucket_counts: dict[str, dict[str, int]] = {}

    for row in logs:
        stats = per_gate_counts.setdefault(
            row.gate_id,
            {"total": 0, "valid": 0, "rejected": 0, "duplicate": 0, "expired": 0, "wrong_gate": 0},
        )
        stats["total"] += 1
        if row.outcome == "valid":
            stats["valid"] += 1
        else:
            stats["rejected"] += 1
            if row.outcome == "already_used":
                stats["duplicate"] += 1
            elif row.outcome == "invalid_or_expired":
                stats["expired"] += 1
            elif row.outcome == "wrong_gate":
                stats["wrong_gate"] += 1

        ts_ist = _as_utc(row.validated_at).astimezone(IST)
        minute_key = ts_ist.strftime("%Y-%m-%d %H:%M")
        b = bucket_counts.setdefault(
            minute_key,
            {"label": ts_ist.strftime("%H:%M"), "admissions": 0, "rejections": 0, "total": 0},
        )
        b["total"] += 1
        if row.outcome == "valid":
            b["admissions"] += 1
        else:
            b["rejections"] += 1

    peak_admissions_per_minute = max(
        (b["admissions"] for b in bucket_counts.values()),
        default=0,
    )

    ordered_keys = sorted(bucket_counts.keys())[-10:]
    minute_buckets = [
        GateThroughputBucketSchema(
            minute_label=bucket_counts[k]["label"],
            admissions=bucket_counts[k]["admissions"],
            rejections=bucket_counts[k]["rejections"],
            total=bucket_counts[k]["total"],
        )
        for k in ordered_keys
    ]

    per_gate_breakdown = [
        GateThroughputGateSchema(
            gate_id=gid,
            gate_name=gate_names.get(gid, gid),
            total_attempts=c["total"],
            successful_admissions=c["valid"],
            rejected_scans=c["rejected"],
            duplicate_attempts=c["duplicate"],
            expired_rejections=c["expired"],
            wrong_gate_rejections=c["wrong_gate"],
        )
        for gid, c in per_gate_counts.items()
    ]

    return GateThroughputResponse(
        venue_id=venue.id,
        venue_name=venue.name,
        total_attempts=total_attempts,
        successful_admissions=successful_admissions,
        rejected_scans=rejected_scans,
        duplicate_attempts=duplicate_attempts,
        expired_rejections=expired_rejections,
        wrong_gate_rejections=wrong_gate_rejections,
        admissions_per_minute=admissions_per_minute,
        peak_admissions_per_minute=peak_admissions_per_minute,
        per_gate_breakdown=per_gate_breakdown,
        minute_buckets=minute_buckets,
        recent_validations=[TicketValidationLogSchema.model_validate(r) for r in logs[:20]],
        generated_at=now_utc,
    )
