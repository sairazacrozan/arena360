import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Bus,
  Car,
  CheckCircle2,
  Clock,
  DoorOpen,
  Minus,
  Plus,
  RefreshCw,
  RotateCcw,
  Shield,
  Sliders,
  TrendingUp,
  UserCheck,
  Users,
  UtensilsCrossed,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Link } from 'react-router-dom';
import StatCard from '../components/StatCard';
import StatusPill from '../components/StatusPill';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useRealtime, useRealtimeEvents } from '../hooks/useRealtime';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';
import { formatNumber } from '../utils/formatters';

function getCongestionTone(level) {
  if (level === 'low') return 'optimal';
  if (level === 'moderate') return 'moderate';
  if (level === 'unavailable') return 'normal';
  return 'attention';
}

function formatSnapshotTime(isoString) {
  try {
    return new Intl.DateTimeFormat('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      timeZone: 'Asia/Kolkata',
    }).format(new Date(isoString));
  } catch {
    return isoString;
  }
}

export default function AdminCommandCenterPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const { selectedVenue, setSelectedVenueId } = useVenue();
  const { vendorBoard, runnerDispatches } = selectedVenue.operations;

  const isAdminAuthorized = isAuthenticated && user?.role === 'admin';

  useEffect(() => {
    if (user?.role === 'admin' && user?.venue_id && selectedVenue?.id !== user.venue_id) {
      setSelectedVenueId(user.venue_id);
    }
  }, [user?.role, user?.venue_id, selectedVenue?.id, setSelectedVenueId]);

  const [gateFlow, setGateFlow] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [selectedSimGateId, setSelectedSimGateId] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [actionFeedback, setActionFeedback] = useState('');
  const [transportOverview, setTransportOverview] = useState(null);
  const [departureEdits, setDepartureEdits] = useState({});
  const [throughputData, setThroughputData] = useState(null);

  const venueId = selectedVenue.id;
  const adminVenueId = user?.venue_id || null;
  const selectedVenueName = selectedVenue.name;

  const loadAdminGateFlow = useCallback(
    async ({ silent = false } = {}) => {
      if (!venueId) return;
      if (!silent) {
        setIsLoading(true);
      }
      setErrorMessage('');
      try {
        const [flowResp, alertsResp] = await Promise.all([
          apiClient.getVenueGateFlow(venueId),
          apiClient.getCongestionAlerts(venueId, false),
        ]);
        setGateFlow(flowResp);
        setAlerts(alertsResp);

        if (isAdminAuthorized && accessToken && adminVenueId === venueId) {
          const [tOverview, throughputResp] = await Promise.all([
            apiClient.getAdminTransportOverview(venueId, accessToken),
            apiClient.getAdminTicketThroughput(venueId, accessToken).catch(() => null),
          ]);
          setTransportOverview(tOverview);
          setThroughputData(throughputResp);
        } else {
          setThroughputData(null);
          const [shResp, pkResp] = await Promise.all([
            apiClient.getVenueShuttles(venueId),
            apiClient.getVenueParking(venueId),
          ]);
          setTransportOverview({
            venue_id: venueId,
            venue_name: selectedVenueName,
            shuttles: shResp.shuttles || [],
            parking_locations: pkResp.parking_locations || [],
            reservations: [],
            total_active_reservations: 0,
            total_reserved_seats: 0,
            total_parking_available: (pkResp.parking_locations || []).reduce(
              (acc, p) => acc + p.available_spaces,
              0
            ),
            total_parking_capacity: (pkResp.parking_locations || []).reduce(
              (acc, p) => acc + p.total_spaces,
              0
            ),
            telemetry_notice: pkResp.occupancy_notice || '',
          });
        }
      } catch (err) {
        if (err?.status === 401) {
          handleUnauthorized();
          return;
        }
        setErrorMessage(
          err?.message ||
            'Unable to load GateFlow admin telemetry from the backend.'
        );
      } finally {
        if (!silent) {
          setIsLoading(false);
        }
      }
    },
    [venueId, isAdminAuthorized, accessToken, adminVenueId, selectedVenueName, handleUnauthorized]
  );

  const { isLive } = useRealtime();

  useEffect(() => {
    const startTimer = window.setTimeout(() => {
      loadAdminGateFlow();
    }, 0);
    return () => {
      window.clearTimeout(startTimer);
    };
  }, [loadAdminGateFlow]);

  useRealtimeEvents(
    [
      'gate.telemetry_updated',
      'gate.congestion_changed',
      'gate.alert_created',
      'ticket.validated',
      'shuttle.availability_changed',
      'shuttle.reservation_created',
      'shuttle.reservation_cancelled',
      'parking.occupancy_changed',
      'order.created',
      'order.status_changed',
    ],
    () => {
      loadAdminGateFlow({ silent: true });
    }
  );

  useEffect(() => {
    if (isLive) return undefined;
    const pollTimer = window.setInterval(() => {
      loadAdminGateFlow({ silent: true });
    }, 10000);
    return () => {
      window.clearInterval(pollTimer);
    };
  }, [isLive, loadAdminGateFlow]);

  const gates = useMemo(() => gateFlow?.gates || [], [gateFlow]);

  const activeSimGateId = useMemo(() => {
    if (gates.some((g) => g.id === selectedSimGateId)) {
      return selectedSimGateId;
    }
    return gates[0]?.id || '';
  }, [gates, selectedSimGateId]);

  const runSimulationAction = async (payload) => {
    if (!isAdminAuthorized || !accessToken || !selectedVenue?.id || isMutating) {
      setErrorMessage('Sign in as an authorized venue administrator to run simulations.');
      return;
    }
    setIsMutating(true);
    setErrorMessage('');
    setActionFeedback('');
    try {
      const resp = await apiClient.simulateVenueQueues(
        selectedVenue.id,
        payload,
        accessToken
      );
      setGateFlow(resp.gateflow);
      setAlerts(resp.gateflow.alerts || []);
      setActionFeedback(resp.message);
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Simulation action failed.');
    } finally {
      setIsMutating(false);
    }
  };

  const handleGatePatch = async (gateId, patchBody, feedbackLabel) => {
    if (!isAdminAuthorized || !accessToken || isMutating) {
      setErrorMessage('Sign in as an authorized venue administrator to adjust counters.');
      return;
    }
    setIsMutating(true);
    setErrorMessage('');
    setActionFeedback('');
    try {
      const updatedFlow = await apiClient.updateAdminGate(
        gateId,
        patchBody,
        accessToken
      );
      setGateFlow(updatedFlow);
      setAlerts(updatedFlow.alerts || []);
      setActionFeedback(feedbackLabel);
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Unable to update gate configuration.');
    } finally {
      setIsMutating(false);
    }
  };

  const handleAcknowledgeAlert = async (alertId) => {
    if (!isAdminAuthorized || !accessToken || isMutating) {
      setErrorMessage('Sign in as an authorized venue administrator to acknowledge alerts.');
      return;
    }
    setIsMutating(true);
    setErrorMessage('');
    try {
      const updatedAlert = await apiClient.acknowledgeCongestionAlert(
        alertId,
        accessToken
      );
      setAlerts((prev) =>
        prev.map((a) => (a.id === updatedAlert.id ? updatedAlert : a))
      );
      setActionFeedback('Alert acknowledged.');
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Failed to acknowledge alert.');
    } finally {
      setIsMutating(false);
    }
  };

  const handleUpdateShuttle = async (shuttleId, patchBody, feedbackLabel) => {
    if (!isAdminAuthorized || !accessToken || isMutating) {
      setErrorMessage('Sign in as an authorized venue administrator to update shuttles.');
      return;
    }
    setIsMutating(true);
    setErrorMessage('');
    try {
      await apiClient.updateAdminShuttle(shuttleId, patchBody, accessToken);
      await loadAdminGateFlow({ silent: true });
      setActionFeedback(feedbackLabel);
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Unable to update shuttle settings.');
    } finally {
      setIsMutating(false);
    }
  };

  const handleUpdateParking = async (parkingId, patchBody, feedbackLabel) => {
    if (!isAdminAuthorized || !accessToken || isMutating) {
      setErrorMessage('Sign in as an authorized venue administrator to update parking occupancy.');
      return;
    }
    setIsMutating(true);
    setErrorMessage('');
    try {
      await apiClient.updateAdminParking(parkingId, patchBody, accessToken);
      await loadAdminGateFlow({ silent: true });
      setActionFeedback(feedbackLabel);
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Unable to update simulated parking availability.');
    } finally {
      setIsMutating(false);
    }
  };

  const summary = gateFlow?.summary || {
    total_waiting: 0,
    average_wait_minutes: null,
    open_gates_count: 0,
    closed_gates_count: 0,
    stale_gates_count: 0,
    active_alerts_count: 0,
    congestion_distribution: { low: 0, moderate: 0, high: 0, critical: 0, unavailable: 0 },
  };

  const comparisonChartData = useMemo(
    () =>
      gates.map((g) => ({
        name: g.short_name,
        queue: g.effective_queue_length,
        waitMins: g.estimated_wait_minutes ?? 0,
      })),
    [gates]
  );

  const historyChartData = useMemo(() => {
    const snaps = gateFlow?.recent_snapshots || [];
    const byTime = new Map();
    for (const s of snaps) {
      const label = formatSnapshotTime(s.recorded_at);
      if (!byTime.has(label)) {
        byTime.set(label, { time: label, totalQueue: 0, avgWait: 0, count: 0 });
      }
      const row = byTime.get(label);
      row.totalQueue += s.queue_length;
      row.avgWait += s.estimated_wait_minutes;
      row.count += 1;
    }
    return Array.from(byTime.values()).map((r) => ({
      time: r.time,
      totalQueue: r.totalQueue,
      avgWait: r.count > 0 ? Math.round(r.avgWait / r.count) : 0,
    }));
  }, [gateFlow]);

  const activeSimGate = gates.find((g) => g.id === activeSimGateId) || null;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded bg-[#B9F34D] px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#142D25]">
                <Shield className="h-3 w-3" strokeWidth={2} />
                Venue Admin Command Center
              </span>
              <span className="rounded border border-[#2B5246] bg-[#19382E] px-2 py-0.5 text-[11px] font-medium text-[#C6D5CE]">
                GateFlow Simulated Telemetry · Non-ML Deterministic Engine
              </span>
            </div>
            <h1 className="mt-2 font-display text-2xl font-bold tracking-tight sm:text-3xl">
              {selectedVenue.name} — Operations
            </h1>
            <p className="mt-1 text-xs text-[#C6D5CE] sm:text-sm">
              {selectedVenue.eventTitle} · Local development demonstration controls
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => loadAdminGateFlow()}
              disabled={isLoading || isMutating}
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#3B6658] bg-[#19382E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#224B3E] cursor-pointer disabled:opacity-60"
            >
              <RefreshCw
                className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh
            </button>
          </div>
        </div>
      </section>

      <div className="flex flex-col gap-3 rounded-xl border border-[#E3E6E1] bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
        <VenueSelector compact />
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {!isAdminAuthorized && authStatus !== 'checking' ? (
            <Link
              to="/login?redirect=/admin"
              className="rounded-lg bg-[#142D25] px-3 py-1.5 font-semibold text-white"
            >
              Sign in as Venue Admin to edit controls
            </Link>
          ) : null}
          {Object.entries(summary.congestion_distribution).map(([lvl, cnt]) => (
            <span
              key={lvl}
              className="rounded-md border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-1 font-medium capitalize text-[#18221D]"
            >
              {lvl}: <strong>{cnt}</strong>
            </span>
          ))}
        </div>
      </div>

      {errorMessage ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-4 text-sm text-[#7A2A18]"
        >
          <span className="inline-flex items-center gap-2 font-medium">
            <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
            {errorMessage}
          </span>
          <button
            type="button"
            onClick={() => loadAdminGateFlow()}
            className="min-h-[40px] rounded-lg bg-[#7A2A18] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
          >
            Retry
          </button>
        </div>
      ) : null}

      {actionFeedback ? (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl border border-[#C9DEC3] bg-[#F1FCE0] px-4 py-3 text-xs font-semibold text-[#142D25]"
        >
          <span>{actionFeedback}</span>
          <button
            type="button"
            onClick={() => setActionFeedback('')}
            className="underline cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      ) : null}

      {/* KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total People Waiting"
          value={formatNumber(summary.total_waiting)}
          hint="Includes temporary GateFlow route holds (Demo)"
          icon={Users}
          accent
        />
        <StatCard
          label="Average Est. Wait"
          value={
            summary.average_wait_minutes === null
              ? 'Unavailable'
              : `${summary.average_wait_minutes} mins`
          }
          hint="Deterministic queue/capacity estimate"
          icon={Clock}
        />
        <StatCard
          label="Entrances Open / Closed"
          value={`${summary.open_gates_count} Open · ${summary.closed_gates_count} Closed`}
          hint={`${summary.stale_gates_count} with delayed telemetry`}
          icon={DoorOpen}
        />
        <StatCard
          label="Active Congestion Alerts"
          value={formatNumber(alerts.length)}
          hint="Auto-deduplicated by gate & condition"
          icon={AlertTriangle}
        />
      </div>

      {/* Telemetry Simulator & Counter Controls */}
      <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sliders className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Demonstration Telemetry Simulator &amp; Counter Controls
            </h2>
          </div>
          <span className="rounded border border-[#E6D5A7] bg-[#FDF9EC] px-2.5 py-1 text-[11px] font-semibold text-[#5C4612]">
            Simulated Demo Controls (Local Dev Only)
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5">
          <div className="flex items-center gap-2">
            <label
              htmlFor="admin-sim-gate-select"
              className="text-xs font-semibold text-[#18221D]"
            >
              Target Gate:
            </label>
            <select
              id="admin-sim-gate-select"
              value={activeSimGateId}
              onChange={(e) => setSelectedSimGateId(e.target.value)}
              className="min-h-[40px] rounded-lg border border-[#D8DED9] bg-white px-3 text-xs font-semibold text-[#18221D]"
            >
              {gates.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.short_name} ({g.effective_queue_length} queued · {g.wait_display})
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            disabled={isMutating || !activeSimGateId}
            onClick={() =>
              runSimulationAction({
                action: 'crowd_surge',
                gate_id: activeSimGateId,
                surge_guests: 120,
              })
            }
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-[#7A2A18] px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90 cursor-pointer disabled:opacity-50"
          >
            <Zap className="h-3.5 w-3.5" aria-hidden="true" />
            Simulate Crowd Surge (+120)
          </button>

          <button
            type="button"
            disabled={isMutating}
            onClick={() =>
              runSimulationAction({
                action: 'redistribute',
                shift_guests: 40,
              })
            }
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-[#142D25] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1E4337] cursor-pointer disabled:opacity-50"
          >
            Simulate Crowd Redistribution (40)
          </button>

          <button
            type="button"
            disabled={isMutating || !activeSimGateId}
            onClick={() =>
              runSimulationAction({
                action: 'stale_telemetry',
                gate_id: activeSimGateId,
              })
            }
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg border border-[#D8DED9] bg-white px-3 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-50"
          >
            Simulate Stale Telemetry
          </button>

          <button
            type="button"
            disabled={isMutating}
            onClick={() => runSimulationAction({ action: 'reset' })}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg border border-[#D8DED9] bg-white px-3 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-50"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Reset Demo Telemetry
          </button>
        </div>

        {activeSimGate ? (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-semibold text-[#526059]">Quick adjust {activeSimGate.short_name}:</span>
            <button
              type="button"
              disabled={isMutating}
              onClick={() =>
                runSimulationAction({
                  action: 'adjust_gate',
                  gate_id: activeSimGate.id,
                  queue_delta: 30,
                })
              }
              className="min-h-[36px] rounded border border-[#D8DED9] bg-[#FAFAF7] px-2.5 py-1 font-medium hover:bg-white cursor-pointer"
            >
              +30 Queue
            </button>
            <button
              type="button"
              disabled={isMutating}
              onClick={() =>
                runSimulationAction({
                  action: 'adjust_gate',
                  gate_id: activeSimGate.id,
                  queue_delta: -30,
                })
              }
              className="min-h-[36px] rounded border border-[#D8DED9] bg-[#FAFAF7] px-2.5 py-1 font-medium hover:bg-white cursor-pointer"
            >
              -30 Queue
            </button>
            <button
              type="button"
              disabled={isMutating}
              onClick={() =>
                runSimulationAction({
                  action: 'adjust_gate',
                  gate_id: activeSimGate.id,
                  arrival_rate_per_min: Math.round((activeSimGate.estimated_arrival_rate + 3) * 10) / 10,
                })
              }
              className="min-h-[36px] rounded border border-[#D8DED9] bg-[#FAFAF7] px-2.5 py-1 font-medium hover:bg-white cursor-pointer"
            >
              +3/m Arrival ({activeSimGate.estimated_arrival_rate}/m)
            </button>
            <button
              type="button"
              disabled={isMutating}
              onClick={() =>
                runSimulationAction({
                  action: 'adjust_gate',
                  gate_id: activeSimGate.id,
                  processing_rate_per_counter: Math.min(20, Math.round((activeSimGate.processing_rate_per_counter + 2) * 10) / 10),
                })
              }
              className="min-h-[36px] rounded border border-[#D8DED9] bg-[#FAFAF7] px-2.5 py-1 font-medium hover:bg-white cursor-pointer"
            >
              +2/m Counter Rate ({activeSimGate.processing_rate_per_counter}/m)
            </button>
          </div>
        ) : null}

        {/* Per-Gate Counter & Open/Close Management */}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead>
              <tr className="border-b border-[#E3E6E1] text-[#526059]">
                <th className="pb-2 font-medium">Gate</th>
                <th className="pb-2 font-medium">Queue / Cap</th>
                <th className="pb-2 font-medium">Est. Wait</th>
                <th className="pb-2 font-medium">5m / 15m / 30m Forecast</th>
                <th className="pb-2 font-medium">Counters</th>
                <th className="pb-2 font-medium">Status</th>
                <th className="pb-2 font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E3E6E1]">
              {gates.map((gate) => {
                const f5 = gate.forecasts.find((f) => f.horizon_minutes === 5);
                const f15 = gate.forecasts.find((f) => f.horizon_minutes === 15);
                const f30 = gate.forecasts.find((f) => f.horizon_minutes === 30);
                return (
                  <tr key={gate.id}>
                    <td className="py-3 font-semibold text-[#18221D]">
                      {gate.short_name}
                      <span className="block text-[11px] font-normal text-[#526059]">
                        {gate.forecast_confidence} conf · {gate.is_stale ? 'Stale' : 'Fresh'}
                      </span>
                    </td>
                    <td className="py-3 text-[#18221D]">
                      {gate.effective_queue_length} / {gate.queue_capacity}
                    </td>
                    <td className="py-3 font-semibold text-[#142D25]">{gate.wait_display}</td>
                    <td className="py-3 text-[#46534D]">
                      {f5?.predicted_queue_length ?? '-'} / {f15?.predicted_queue_length ?? '-'} / {f30?.predicted_queue_length ?? '-'}
                    </td>
                    <td className="py-3">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          aria-label={`Decrease active counters for ${gate.short_name}`}
                          disabled={isMutating || gate.open_counters <= 0}
                          onClick={() =>
                            handleGatePatch(
                              gate.id,
                              { open_counters: gate.open_counters - 1 },
                              `Decreased counters at ${gate.short_name}.`
                            )
                          }
                          className="flex h-8 w-8 items-center justify-center rounded border border-[#D8DED9] bg-white cursor-pointer disabled:opacity-40"
                        >
                          <Minus className="h-3.5 w-3.5" />
                        </button>
                        <span className="min-w-[3rem] text-center font-semibold">
                          {gate.open_counters}/{gate.total_counters}
                        </span>
                        <button
                          type="button"
                          aria-label={`Increase active counters for ${gate.short_name}`}
                          disabled={isMutating || gate.open_counters >= gate.total_counters}
                          onClick={() =>
                            handleGatePatch(
                              gate.id,
                              { open_counters: gate.open_counters + 1 },
                              `Opened additional counter at ${gate.short_name}.`
                            )
                          }
                          className="flex h-8 w-8 items-center justify-center rounded bg-[#142D25] text-white cursor-pointer disabled:opacity-40"
                        >
                          <Plus className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                    <td className="py-3">
                      <StatusPill
                        label={gate.friendly_congestion_label}
                        tone={getCongestionTone(gate.congestion_level)}
                      />
                    </td>
                    <td className="py-3">
                      <button
                        type="button"
                        disabled={isMutating}
                        onClick={() =>
                          handleGatePatch(
                            gate.id,
                            {
                              operating_status:
                                gate.operating_status === 'Closed' ? 'Optimal' : 'Closed',
                            },
                            `${gate.short_name} marked ${
                              gate.operating_status === 'Closed' ? 'Open' : 'Closed'
                            }.`
                          )
                        }
                        className="min-h-[36px] rounded border border-[#D8DED9] bg-white px-2.5 py-1 font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer disabled:opacity-50"
                      >
                        {gate.operating_status === 'Closed' ? 'Reopen' : 'Close'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Alerts + Suggestions + Charts */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Active Congestion Alerts with Acknowledge */}
        <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-[#7A2A18]" strokeWidth={1.75} />
              <h2 className="font-display text-base font-bold text-[#18221D]">
                Active Congestion Alerts ({alerts.length})
              </h2>
            </div>
            <span className="text-[11px] text-[#526059]">Deduplicated</span>
          </div>

          {alerts.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[#D8DED9] bg-[#FAFAF7] p-6 text-center text-xs text-[#526059]">
              No active congestion alerts for {selectedVenue.name}.
            </div>
          ) : (
            <div className="space-y-2.5">
              {alerts.map((alert) => (
                <div
                  key={alert.id}
                  className="rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 font-semibold text-[#7A2A18]">
                      <AlertTriangle className="h-3.5 w-3.5" strokeWidth={2} />
                      {alert.title}
                    </span>
                    <StatusPill label={alert.severity} tone="attention" />
                  </div>
                  <p className="mt-1 text-[#35433D]">{alert.detail}</p>
                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[#E8C5BA]/60 pt-2">
                    <span className="text-[11px] text-[#526059]">
                      {alert.timestamp_label}
                    </span>
                    {alert.is_acknowledged ? (
                      <span className="inline-flex items-center gap-1 font-semibold text-[#142D25]">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Acknowledged ({alert.acknowledged_by})
                      </span>
                    ) : (
                      <button
                        type="button"
                        disabled={isMutating}
                        onClick={() => handleAcknowledgeAlert(alert.id)}
                        className="min-h-[36px] rounded bg-[#142D25] px-3 py-1 font-semibold text-white hover:bg-[#1E4337] cursor-pointer disabled:opacity-50"
                      >
                        Acknowledge
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Administrative Redistribution Suggestions */}
        <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h2 className="font-display text-base font-bold text-[#18221D]">
                Staff &amp; Redistribution Advisor
              </h2>
            </div>
            <span className="text-[11px] text-[#526059]">Advisory Only</span>
          </div>

          {(gateFlow?.suggestions || []).length === 0 ? (
            <div className="rounded-lg border border-dashed border-[#D8DED9] bg-[#FAFAF7] p-6 text-center text-xs text-[#526059]">
              Gate loads are balanced; no counter changes suggested right now.
            </div>
          ) : (
            <div className="space-y-2.5">
              {gateFlow.suggestions.map((sug) => (
                <div
                  key={sug.id}
                  className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[#18221D]">{sug.title}</span>
                    <StatusPill
                      label={`${sug.priority} Priority`}
                      tone={sug.priority === 'High' ? 'attention' : 'moderate'}
                    />
                  </div>
                  <p className="mt-1 text-[#35433D]">{sug.detail}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Recharts Comparison & Historical Queue Trends */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-6">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-[#142D25]" />
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Gate Queue &amp; Wait Comparison (Simulated)
            </h2>
          </div>
          <div className="mt-4 h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonChartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E6E1" vertical={false} />
                <XAxis dataKey="name" tick={{ fill: '#526059', fontSize: 11 }} />
                <YAxis tick={{ fill: '#526059', fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="queue" name="Queued Guests" fill="#142D25" radius={[4, 4, 0, 0]} />
                <Bar dataKey="waitMins" name="Est. Wait (m)" fill="#B9F34D" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-6">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#142D25]" />
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Historical Queue Trend (Neon Snapshots)
            </h2>
          </div>
          <div className="mt-4 h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={historyChartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E6E1" vertical={false} />
                <XAxis dataKey="time" tick={{ fill: '#526059', fontSize: 11 }} />
                <YAxis tick={{ fill: '#526059', fontSize: 11 }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="totalQueue"
                  name="Total Queue Snapshot"
                  stroke="#142D25"
                  strokeWidth={2}
                  fill="#B9F34D"
                  fillOpacity={0.35}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {/* SeatServe Food Delivery Operations */}
      <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <UtensilsCrossed className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
            <h2 className="font-display text-base font-bold text-[#18221D]">
              SeatServe — Kitchen &amp; Runner Overview (Demo)
            </h2>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[400px] text-left text-xs">
              <thead>
                <tr className="border-b border-[#E3E6E1] text-[#526059]">
                  <th className="pb-2 font-medium">Order</th>
                  <th className="pb-2 font-medium">Location ({selectedVenue.typeLabel})</th>
                  <th className="pb-2 font-medium">Vendor</th>
                  <th className="pb-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E3E6E1]">
                {vendorBoard.map((order) => (
                  <tr key={order.id}>
                    <td className="py-2.5 font-semibold text-[#18221D]">{order.id}</td>
                    <td className="py-2.5 text-[#526059]">{order.destinationLabel}</td>
                    <td className="py-2.5 text-[#18221D]">{order.vendorName}</td>
                    <td className="py-2.5">
                      <StatusPill
                        label={order.status}
                        tone={order.status === 'Ready for Runner' ? 'optimal' : 'normal'}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-2">
            {runnerDispatches.map((run) => (
              <div
                key={run.id}
                className="flex items-center justify-between rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5 text-xs"
              >
                <div>
                  <p className="font-semibold text-[#18221D]">
                    {run.id} → {run.dropoffLabel}
                  </p>
                  <p className="text-[#526059]">
                    Pickup: {run.pickupKiosk} · ~{run.walkMinutes}m walk
                  </p>
                </div>
                <StatusPill label={run.status} tone="normal" />
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Shuttle & Parking Operations */}
      <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bus className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Shuttle Capacity &amp; Simulated Parking Management
            </h2>
          </div>
          {transportOverview ? (
            <div className="flex flex-wrap items-center gap-2 text-xs text-[#46534D]">
              <span className="rounded bg-[#FAFAF7] px-2.5 py-1 border border-[#E3E6E1]">
                Active Reservations: <strong>{transportOverview.total_active_reservations}</strong> ({transportOverview.total_reserved_seats} seats)
              </span>
              <span className="rounded bg-[#FAFAF7] px-2.5 py-1 border border-[#E3E6E1]">
                Parking Open: <strong>{transportOverview.total_parking_available}</strong> / {transportOverview.total_parking_capacity}
              </span>
            </div>
          ) : null}
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Shuttles Control */}
          <div className="space-y-3 lg:col-span-7">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#526059]">
              Shuttles &amp; Departure Windows
            </h3>
            {(transportOverview?.shuttles || []).map((shuttle) => {
              const draftWindow =
                departureEdits[shuttle.id] !== undefined
                  ? departureEdits[shuttle.id]
                  : shuttle.departure_window;
              const isUnavailable = !shuttle.is_bookable;
              return (
                <div
                  key={shuttle.id}
                  className={`rounded-lg border p-3.5 text-xs ${
                    isUnavailable
                      ? 'border-[#E8C5BA] bg-[#FDF9F7]'
                      : 'border-[#E3E6E1] bg-[#FAFAF7]'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-[#18221D]">{shuttle.route_name}</p>
                      <p className="text-[#526059]">
                        {shuttle.bay} · {shuttle.seats_remaining}/{shuttle.capacity} seats left ·{' '}
                        {shuttle.is_accessible ? 'Accessible' : 'Standard'}
                      </p>
                    </div>
                    <StatusPill
                      label={shuttle.status}
                      tone={
                        shuttle.status === 'Available'
                          ? 'optimal'
                          : shuttle.status === 'Filling Fast'
                            ? 'moderate'
                            : 'attention'
                      }
                    />
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <label className="sr-only" htmlFor={`dep-${shuttle.id}`}>
                      Departure window for {shuttle.route_name}
                    </label>
                    <input
                      id={`dep-${shuttle.id}`}
                      type="text"
                      value={draftWindow}
                      onChange={(e) =>
                        setDepartureEdits((prev) => ({
                          ...prev,
                          [shuttle.id]: e.target.value,
                        }))
                      }
                      className="min-h-[36px] flex-1 rounded-md border border-[#D8DED9] bg-white px-2.5 text-xs text-[#18221D]"
                    />
                    <button
                      type="button"
                      disabled={!isAdminAuthorized || isMutating || !draftWindow.trim()}
                      onClick={() =>
                        handleUpdateShuttle(
                          shuttle.id,
                          { departure_window: draftWindow.trim() },
                          `Updated departure window for ${shuttle.route_name}`
                        )
                      }
                      className="min-h-[36px] rounded-md border border-[#E3E6E1] bg-white px-3 py-1 font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-45"
                    >
                      Save Time
                    </button>
                    <select
                      aria-label={`Operating status for ${shuttle.route_name}`}
                      disabled={!isAdminAuthorized || isMutating}
                      value={shuttle.status}
                      onChange={(e) => {
                        const nextStatus = e.target.value;
                        const patch = { status: nextStatus };
                        if (nextStatus === 'Available' && shuttle.seats_remaining === 0) {
                          patch.seats_remaining = Math.min(10, shuttle.capacity);
                        }
                        handleUpdateShuttle(
                          shuttle.id,
                          patch,
                          `Set ${shuttle.route_name} status to ${nextStatus}`
                        );
                      }}
                      className="min-h-[36px] rounded-md border border-[#D8DED9] bg-white px-2 py-1 font-medium text-[#18221D] disabled:opacity-45"
                    >
                      <option value="Available">Available</option>
                      <option value="Filling Fast">Filling Fast</option>
                      <option value="Full">Full</option>
                      <option value="Departed">Departed</option>
                      <option value="Cancelled">Cancelled</option>
                      <option value="Unavailable">Unavailable</option>
                    </select>
                  </div>
                </div>
              );
            })}

            {(transportOverview?.reservations || []).length > 0 ? (
              <div className="pt-2">
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#526059]">
                  Recent Shuttle Reservations
                </h3>
                <div className="max-h-44 space-y-1.5 overflow-y-auto">
                  {transportOverview.reservations.slice(0, 8).map((res) => (
                    <div
                      key={res.id}
                      className="flex items-center justify-between rounded-md border border-[#E3E6E1] bg-white px-3 py-2 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-[#18221D]">
                          {res.reservation_reference}
                        </span>{' '}
                        · {res.user_display_name} ({res.seats_reserved} seats) · {res.route_name}
                      </div>
                      <StatusPill
                        label={res.status}
                        tone={
                          res.status === 'Reserved'
                            ? 'optimal'
                            : res.status === 'Cancelled'
                              ? 'attention'
                              : 'normal'
                        }
                      />
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </div>

          {/* Simulated Parking Occupancy Controls */}
          <div className="space-y-3 lg:col-span-5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#526059]">
                Simulated Parking Occupancy
              </h3>
              <span className="inline-flex items-center gap-1 text-[11px] text-[#526059]">
                <Car className="h-3.5 w-3.5 text-[#142D25]" />
                Demo simulation only
              </span>
            </div>

            {(transportOverview?.parking_locations || []).map((lot) => (
              <div
                key={lot.id}
                className="space-y-2.5 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-[#18221D]">{lot.zone_name}</p>
                    <p className="text-[#526059]">
                      {lot.occupied_spaces}/{lot.total_spaces} occupied ({lot.occupancy_percent}%) ·{' '}
                      {lot.available_spaces} open
                    </p>
                  </div>
                  <StatusPill
                    label={lot.operating_status}
                    tone={
                      lot.operating_status === 'Open'
                        ? 'optimal'
                        : lot.operating_status === 'Filling Fast'
                          ? 'moderate'
                          : 'attention'
                    }
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={!isAdminAuthorized || isMutating || lot.occupied_spaces === 0}
                    onClick={() =>
                      handleUpdateParking(
                        lot.id,
                        { occupied_spaces: Math.max(0, lot.occupied_spaces - 15) },
                        `Simulated -15 cars in ${lot.zone_name}`
                      )
                    }
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-md border border-[#E3E6E1] bg-white px-2.5 py-1 font-medium text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-45"
                  >
                    <Minus className="h-3.5 w-3.5" />
                    15 Cars
                  </button>
                  <button
                    type="button"
                    disabled={
                      !isAdminAuthorized ||
                      isMutating ||
                      lot.occupied_spaces >= lot.total_spaces
                    }
                    onClick={() =>
                      handleUpdateParking(
                        lot.id,
                        { occupied_spaces: Math.min(lot.total_spaces, lot.occupied_spaces + 15) },
                        `Simulated +15 cars in ${lot.zone_name}`
                      )
                    }
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-md border border-[#E3E6E1] bg-white px-2.5 py-1 font-medium text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-45"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    15 Cars
                  </button>
                  <select
                    aria-label={`Parking status for ${lot.zone_name}`}
                    disabled={!isAdminAuthorized || isMutating}
                    value={lot.operating_status}
                    onChange={(e) => {
                      const next = e.target.value;
                      const patch = { operating_status: next };
                      if (next === 'Open' && lot.occupied_spaces >= lot.total_spaces) {
                        patch.occupied_spaces = Math.max(0, lot.total_spaces - 20);
                      }
                      handleUpdateParking(
                        lot.id,
                        patch,
                        `Set ${lot.zone_name} status to ${next}`
                      );
                    }}
                    className="min-h-[36px] rounded-md border border-[#D8DED9] bg-white px-2 py-1 font-medium text-[#18221D] disabled:opacity-45"
                  >
                    <option value="Open">Open</option>
                    <option value="Filling Fast">Filling Fast</option>
                    <option value="Full">Full</option>
                    <option value="Closed">Closed</option>
                  </select>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Live Gate-Scan Throughput Monitoring (Application Scan Logs, Non-Simulated) */}
      <section
        aria-label="Gate-scan throughput monitoring"
        className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Gate-Scan Throughput Monitoring · {selectedVenueName}
            </h2>
            <p className="text-xs text-[#46534D]">
              Live gate validation attempts and admission throughput from PostgreSQL scan records (distinct from simulated queue estimates above).
            </p>
          </div>
          <span className="rounded border border-[#C9DEC3] bg-[#F1FCE0] px-2.5 py-1 text-[11px] font-semibold text-[#142D25]">
            Actual App Scan Logs (Non-Simulated)
          </span>
        </div>

        {!isAdminAuthorized || adminVenueId !== venueId ? (
          <div className="rounded-lg border border-dashed border-[#D8DED9] bg-[#FAFAF7] p-4 text-xs text-[#526059]">
            Sign in as the authorized administrator for {selectedVenueName} to view live gate-scan throughput and sanitized scan audit activity.
          </div>
        ) : throughputData ? (
          <div className="space-y-5">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5">
                <p className="text-[11px] font-semibold text-[#526059]">Total Validation Attempts</p>
                <p className="mt-1 font-display text-xl font-bold text-[#18221D]">
                  {formatNumber(throughputData.total_attempts)}
                </p>
                <p className="mt-0.5 text-[11px] text-[#46534D]">
                  {formatNumber(throughputData.successful_admissions)} admitted · {formatNumber(throughputData.rejected_scans)} rejected
                </p>
              </div>
              <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5">
                <p className="text-[11px] font-semibold text-[#526059]">Admissions Rate (15m avg)</p>
                <p className="mt-1 font-display text-xl font-bold text-[#142D25]">
                  {throughputData.admissions_per_minute} / min
                </p>
                <p className="mt-0.5 text-[11px] text-[#46534D]">
                  Peak: {throughputData.peak_admissions_per_minute} admissions/min
                </p>
              </div>
              <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5">
                <p className="text-[11px] font-semibold text-[#526059]">Duplicate Entry Blocks</p>
                <p className="mt-1 font-display text-xl font-bold text-[#7A2A18]">
                  {formatNumber(throughputData.duplicate_attempts)}
                </p>
                <p className="mt-0.5 text-[11px] text-[#46534D]">Blocked by atomic row lock</p>
              </div>
              <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5">
                <p className="text-[11px] font-semibold text-[#526059]">Expired / Ineligible Scans</p>
                <p className="mt-1 font-display text-xl font-bold text-[#5C4612]">
                  {formatNumber(throughputData.expired_rejections + throughputData.wrong_gate_rejections)}
                </p>
                <p className="mt-0.5 text-[11px] text-[#46534D]">
                  {formatNumber(throughputData.expired_rejections)} expired · {formatNumber(throughputData.wrong_gate_rejections)} wrong gate
                </p>
              </div>
            </div>

            <div className="grid gap-5 lg:grid-cols-12">
              <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-4 lg:col-span-7">
                <h3 className="text-xs font-bold text-[#18221D]">
                  Per-Gate Scan Breakdown (Admitted vs Rejected)
                </h3>
                <div className="mt-3 h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={throughputData.per_gate_breakdown || []}
                      margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E3E6E1" vertical={false} />
                      <XAxis dataKey="gate_name" tick={{ fill: '#46534D', fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fill: '#46534D', fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Bar
                        dataKey="successful_admissions"
                        name="Admitted"
                        fill="#142D25"
                        radius={[4, 4, 0, 0]}
                      />
                      <Bar
                        dataKey="rejected_scans"
                        name="Rejected"
                        fill="#B54B34"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-4 lg:col-span-5">
                <h3 className="text-xs font-bold text-[#18221D]">
                  Recent Sanitized Validation Activity
                </h3>
                {throughputData.recent_validations?.length ? (
                  <div className="mt-2.5 max-h-56 space-y-2 overflow-y-auto pr-1">
                    {throughputData.recent_validations.slice(0, 8).map((ev) => (
                      <div
                        key={ev.id}
                        className="rounded border border-[#E3E6E1] bg-white px-3 py-2 text-[11px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-bold text-[#142D25]">
                            {ev.submitted_reference}
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 font-semibold ${
                              ev.outcome === 'valid'
                                ? 'bg-[#F1FCE0] text-[#142D25]'
                                : 'bg-[#FDF3F0] text-[#7A2A18]'
                            }`}
                          >
                            {ev.outcome.replace('_', ' ')}
                          </span>
                        </div>
                        <p className="mt-0.5 text-[#46534D]">
                          Gate: {ev.gate_id} · {formatSnapshotTime(ev.validated_at)} IST
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="mt-3 text-xs text-[#526059]">
                    No gate scan attempts recorded at {selectedVenueName} yet.
                  </p>
                )}
              </div>
            </div>
          </div>
        ) : (
          <p className="text-xs text-[#526059]">Loading gate-scan throughput metrics...</p>
        )}
      </section>
    </div>
  );
}
