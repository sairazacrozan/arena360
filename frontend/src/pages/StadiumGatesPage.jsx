import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Accessibility,
  AlertTriangle,
  ArrowLeftRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  DoorOpen,
  Info,
  MapPin,
  RefreshCw,
  RotateCcw,
  Timer,
  TrendingUp,
  Users,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import InteractiveVenueMap from '../components/InteractiveVenueMap';
import PageHeader from '../components/PageHeader';
import SecurityBagGuide from '../components/SecurityBagGuide';
import StatusPill from '../components/StatusPill';
import TicketValidationCard from '../components/TicketValidationCard';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useRealtime, useRealtimeEvents } from '../hooks/useRealtime';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';

function getToneFromCongestion(level) {
  if (level === 'low') return 'optimal';
  if (level === 'moderate') return 'moderate';
  if (level === 'unavailable') return 'normal';
  return 'attention';
}

function formatIstTimestamp(isoString) {
  if (!isoString) return 'Just now';
  try {
    return new Intl.DateTimeFormat('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      timeZone: 'Asia/Kolkata',
    }).format(new Date(isoString)) + ' IST';
  } catch {
    return isoString;
  }
}

export default function StadiumGatesPage() {
  const { user, accessToken, isAuthenticated } = useAuth();
  const { selectedVenue } = useVenue();
  const [filter, setFilter] = useState('all');
  const [requireAccessible, setRequireAccessible] = useState(false);
  const [partySize, setPartySize] = useState(1);
  const [showAdvancedForecast, setShowAdvancedForecast] = useState(false);

  const [gateFlow, setGateFlow] = useState(null);
  const [recommendation, setRecommendation] = useState(null);
  const [savedParkingPin, setSavedParkingPin] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isReserving, setIsReserving] = useState(false);
  const [issuingPass, setIssuingPass] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  const venueId = selectedVenue.id;
  const userRole = user?.role || null;
  const isAuthVisitor = isAuthenticated && userRole === 'visitor';
  const visitorId = isAuthVisitor ? user?.id || null : null;
  const visitorToken = isAuthenticated ? accessToken : null;

  const fetchGateFlowData = useCallback(
    async ({ silent = false } = {}) => {
      if (!venueId) return;
      if (!silent) {
        setIsLoading(true);
      }
      setErrorMessage('');
      try {
        const [flowResp, recResp] = await Promise.all([
          apiClient.getVenueGateFlow(venueId, null, visitorToken),
          apiClient.getGateRecommendation(
            venueId,
            {
              ticket_id: null,
              user_id: visitorId,
              require_accessible: requireAccessible,
              party_size: partySize,
              reserve_allocation: false,
            },
            visitorToken
          ),
        ]);
        setGateFlow(flowResp);
        setRecommendation(recResp);
        if (visitorToken && venueId && (userRole === 'visitor' || userRole === 'admin')) {
          try {
            const pin = await apiClient.getMyParkingPin(venueId, visitorToken);
            setSavedParkingPin(pin || null);
          } catch {
            setSavedParkingPin(null);
          }
        } else {
          setSavedParkingPin(null);
        }
      } catch (err) {
        setErrorMessage(
          err?.message ||
            'Unable to fetch entrance queue estimates right now. Please try again.'
        );
      } finally {
        if (!silent) {
          setIsLoading(false);
        }
      }
    },
    [venueId, userRole, visitorId, visitorToken, requireAccessible, partySize]
  );

  const { isLive } = useRealtime();

  // Initial load & live/reconnect catch-up
  useEffect(() => {
    const startTimer = window.setTimeout(() => {
      fetchGateFlowData();
    }, 0);
    return () => {
      window.clearTimeout(startTimer);
    };
  }, [fetchGateFlowData]);

  // Real-time GateFlow updates over WebSockets
  useRealtimeEvents(
    ['gate.telemetry_updated', 'gate.congestion_changed', 'gate.alert_created'],
    () => {
      fetchGateFlowData({ silent: true });
    }
  );

  // Sync missed updates upon WebSocket connection recovery
  useEffect(() => {
    if (!isLive) return undefined;
    const timer = window.setTimeout(() => {
      fetchGateFlowData({ silent: true });
    }, 50);
    return () => window.clearTimeout(timer);
  }, [isLive, fetchGateFlowData]);

  // Fallback 10s REST polling when WebSockets disconnect or in guest mode
  useEffect(() => {
    if (isLive) return undefined;
    const pollTimer = window.setInterval(() => {
      fetchGateFlowData({ silent: true });
    }, 10000);
    return () => {
      window.clearInterval(pollTimer);
    };
  }, [isLive, fetchGateFlowData]);

  const handleReserveRoute = async () => {
    if (!venueId || isReserving) return;
    setIsReserving(true);
    setErrorMessage('');
    try {
      const recResp = await apiClient.getGateRecommendation(
        venueId,
        {
          ticket_id: null,
          user_id: visitorId,
          require_accessible: requireAccessible,
          party_size: partySize,
          reserve_allocation: true,
        },
        visitorToken
      );
      setRecommendation(recResp);
      const flowResp = await apiClient.getVenueGateFlow(venueId, null, visitorToken);
      setGateFlow(flowResp);
    } catch (err) {
      setErrorMessage(
        err?.message || 'Unable to hold an entry route right now.'
      );
    } finally {
      setIsReserving(false);
    }
  };

  // Merge live backend GateFlow gates back into InteractiveVenueMap shape
  const liveVenueForMap = useMemo(() => {
    if (!gateFlow?.gates) return selectedVenue;
    const recId = recommendation?.recommended_gate?.gate?.id || null;
    return {
      ...selectedVenue,
      gateFlow: {
        ...selectedVenue.gateFlow,
        recommendedEntranceId: recId || selectedVenue.gateFlow.recommendedEntranceId,
      },
      accessPoints: gateFlow.gates.map((g) => ({
        id: g.id,
        name: g.name,
        shortName: g.short_name,
        zone: g.zone,
        waitMinutes: g.estimated_wait_minutes ?? 'Unavailable',
        queueDepth: g.effective_queue_length,
        openCounters: `${g.open_counters} of ${g.total_counters} lanes`,
        status: g.operating_status,
        friendlyLabel: g.friendly_congestion_label,
        congestionLevel: g.congestion_level,
        isStale: Boolean(g.is_stale),
        lastTelemetryAt: g.last_telemetry_at,
        eligible: g.is_eligible,
        accessible: g.is_accessible,
        closed: !g.is_available,
        restricted: g.operating_status === 'Restricted',
        accessibilityDetail: g.accessibility_detail,
        detail: g.directions,
        mapX: g.map_x,
        mapY: g.map_y,
      })),
    };
  }, [selectedVenue, gateFlow, recommendation]);

  const liveGates = useMemo(() => gateFlow?.gates || [], [gateFlow]);

  const visibleGates = useMemo(() => {
    return liveGates.filter((gate) => {
      if (filter === 'eligible') return gate.is_eligible && gate.is_available;
      if (filter === 'accessible') return gate.is_accessible && gate.is_available;
      if (filter === 'fast') {
        return (
          gate.is_available &&
          gate.estimated_wait_minutes !== null &&
          gate.estimated_wait_minutes <= 10
        );
      }
      return true;
    });
  }, [liveGates, filter]);

  const forecastChartData = useMemo(() => {
    return liveGates.map((g) => {
      const f5 = g.forecasts.find((f) => f.horizon_minutes === 5);
      const f15 = g.forecasts.find((f) => f.horizon_minutes === 15);
      const f30 = g.forecasts.find((f) => f.horizon_minutes === 30);
      return {
        name: g.short_name,
        now: g.effective_queue_length,
        in5m: f5 ? f5.predicted_queue_length : 0,
        in15m: f15 ? f15.predicted_queue_length : 0,
        in30m: f30 ? f30.predicted_queue_length : 0,
      };
    });
  }, [liveGates]);

  const recGate = recommendation?.recommended_gate?.gate || null;
  const anyStale = liveGates.some((g) => g.is_stale);

  return (
    <div className="space-y-6">
      <PageHeader
        title={selectedVenue.terminology.accessTitle}
        subtitle={selectedVenue.terminology.accessSubtitle}
        action={
          <button
            type="button"
            onClick={() => fetchGateFlowData()}
            disabled={isLoading}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-3.5 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            Refresh queues
          </button>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <VenueSelector compact />

        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[#E3E6E1] bg-white px-3.5 py-2">
          <label className="inline-flex min-h-[44px] items-center gap-2 text-xs font-semibold text-[#18221D] cursor-pointer">
            <input
              type="checkbox"
              checked={requireAccessible}
              onChange={(e) => setRequireAccessible(e.target.checked)}
              className="h-4 w-4 accent-[#142D25]"
            />
            <Accessibility className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
            Step-free entry needed
          </label>

          <label className="inline-flex min-h-[44px] items-center gap-2 border-l border-[#E3E6E1] pl-3 text-xs font-semibold text-[#18221D]">
            <Users className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
            <span>Group:</span>
            <select
              aria-label="Party size"
              value={partySize}
              onChange={(e) => setPartySize(Number(e.target.value))}
              className="min-h-[36px] rounded border border-[#D8DED9] bg-[#FAFAF7] px-2 text-xs font-bold text-[#18221D]"
            >
              {[1, 2, 3, 4, 5, 6].map((n) => (
                <option key={n} value={n}>
                  {n} {n === 1 ? 'guest' : 'guests'}
                </option>
              ))}
            </select>
          </label>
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
            onClick={() => fetchGateFlowData()}
            className="min-h-[44px] rounded-lg bg-[#7A2A18] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
          >
            Try again
          </button>
        </div>
      ) : null}

      {anyStale ? (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-[#E6D5A7] bg-[#FDF9EC] p-4 text-xs text-[#5C4612]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            <strong>Delayed telemetry notice:</strong> One or more entrances have simulated queue updates older than {gateFlow?.stale_threshold_minutes || 15} minutes and are excluded from recommendations until refreshed.
          </p>
        </div>
      ) : null}

      {isLoading && !gateFlow ? (
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#46534D]">
          Checking entrance queues and eligibility for {selectedVenue.name}...
        </div>
      ) : null}

      {isAuthVisitor && recommendation && !recommendation.ticket_id ? (
        <div
          role="status"
          className="flex flex-col gap-3 rounded-xl border border-[#E6D5A7] bg-[#FDF9EC] p-4 text-xs text-[#5C4612] sm:flex-row sm:items-center sm:justify-between"
        >
          <div>
            <p className="font-display text-sm font-bold text-[#18221D]">
              Exploring {selectedVenue.name} without a pass
            </p>
            <p className="mt-0.5">
              Get a free demonstration venue pass (not a real ticket) so GateFlow can match your pass&apos;s permitted gates and unlock shuttles.
            </p>
          </div>
          <button
            type="button"
            disabled={issuingPass}
            onClick={async () => {
              if (!accessToken || issuingPass) return;
              setIssuingPass(true);
              try {
                await apiClient.issueDemoPass(accessToken, venueId, requireAccessible);
                await fetchGateFlowData();
              } catch (err) {
                setErrorMessage(err?.message || 'Unable to obtain a demonstration pass.');
              } finally {
                setIssuingPass(false);
              }
            }}
            className="inline-flex min-h-[44px] shrink-0 items-center justify-center rounded-lg bg-[#142D25] px-4 py-2 text-xs font-bold text-white hover:bg-[#1C3D32] cursor-pointer disabled:opacity-60"
          >
            {issuingPass ? 'Issuing demo pass...' : 'Get a venue pass'}
          </button>
        </div>
      ) : null}

      {/* Smart Gate Recommendation Card */}
      {recommendation ? (
        recommendation.has_recommendation && recGate ? (
          <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6">
            <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-block rounded-full bg-[#B9F34D] px-3 py-0.5 text-xs font-bold text-[#142D25]">
                    Best entrance for your pass
                  </span>
                  <span className="rounded-full border border-[#3B6658] bg-[#19382E] px-2.5 py-0.5 text-xs text-[#DCE6E1]">
                    {recommendation.data_freshness === 'fresh' ? 'Recent demo estimate' : 'Stale estimate'}
                  </span>
                </div>
                <h2 className="font-display text-2xl font-extrabold tracking-tight">
                  {recommendation.headline}
                </h2>
                <p className="text-sm text-[#E5ECE8]">{recommendation.explanation}</p>
                <p className="inline-flex items-center gap-1.5 text-xs text-[#DCE6E1]">
                  <MapPin className="h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={1.75} aria-hidden="true" />
                  <span>
                    {recGate.directions} · {recGate.open_counters} of {recGate.total_counters} counters open · {recGate.effective_queue_length} queued
                  </span>
                </p>
              </div>

              <div className="flex flex-col gap-2.5 shrink-0 rounded-xl border border-[#25473C] bg-[#19382E] p-4 sm:min-w-[250px]">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#B9F34D]">
                  <Timer className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                  Potential Time Savings (Estimated)
                </span>
                <p className="font-display text-3xl font-extrabold text-white">
                  ~{recommendation.potential_time_savings_mins} mins
                </p>
                <p className="text-xs text-[#C6D5CE]">
                  Est. total entry time: {recommendation.estimated_total_entry_mins} mins (wait + walk)
                </p>
                <button
                  type="button"
                  onClick={handleReserveRoute}
                  disabled={isReserving}
                  className="mt-1 min-h-[44px] rounded-lg bg-[#B9F34D] px-3.5 py-2 text-xs font-bold text-[#142D25] hover:brightness-95 cursor-pointer disabled:opacity-60"
                >
                  {isReserving ? 'Holding spot...' : `Notify GateFlow I'm heading here (${partySize})`}
                </button>
                {recommendation.allocation_expires_at ? (
                  <p className="text-[11px] text-[#B9F34D]">
                    Temporary estimate hold active until {formatIstTimestamp(recommendation.allocation_expires_at)}
                  </p>
                ) : null}
              </div>
            </div>

            {recommendation.alternative_gates.length > 0 ? (
              <div className="mt-5 rounded-lg border border-[#25473C] bg-[#19382E] p-3.5">
                <div className="flex items-center gap-2 text-xs font-semibold text-[#B9F34D]">
                  <ArrowLeftRight className="h-4 w-4" aria-hidden="true" />
                  Alternative Eligible Entrances
                </div>
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {recommendation.alternative_gates.map((alt) => (
                    <div
                      key={alt.gate.id}
                      className="flex items-center justify-between rounded-md border border-[#2C5548] bg-[#142D25] px-3 py-2 text-xs"
                    >
                      <span className="font-semibold text-white">{alt.gate.name}</span>
                      <span className="text-[#DCE6E1]">
                        {alt.gate.wait_display} · {alt.gate.friendly_congestion_label}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </section>
        ) : (
          <section
            role="status"
            className="rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-5 text-[#7A2A18]"
          >
            <h2 className="font-display text-lg font-bold">
              {recommendation.headline}
            </h2>
            <p className="mt-1 text-sm">{recommendation.explanation}</p>
            {recommendation.staff_guidance ? (
              <p className="mt-2 text-xs font-semibold">{recommendation.staff_guidance}</p>
            ) : null}
            {recommendation.excluded_gates.length > 0 ? (
              <ul className="mt-3 space-y-1 text-xs">
                {recommendation.excluded_gates.map((ex) => (
                  <li key={ex.gate_id}>
                    <strong>{ex.gate_name}:</strong> {ex.reason}
                  </li>
                ))}
              </ul>
            ) : null}
          </section>
        )
      ) : null}

      {/* Interactive Venue Map synced with live GateFlow data */}
      <InteractiveVenueMap venue={liveVenueForMap} savedParkingPin={savedParkingPin} />

      {/* Entrance List with Plain-Language Status Labels */}
      <section className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-display text-lg font-bold text-[#18221D]">
              All Entrances (Estimated Wait &amp; Capacity)
            </h2>
            <p className="text-sm text-[#46534D]">
              Updates automatically every 10 seconds from simulated demo telemetry. Only open, eligible entrances are recommended.
            </p>
          </div>

          <div
            className="flex flex-wrap gap-1.5 rounded-lg border border-[#E3E6E1] bg-white p-1"
            role="group"
            aria-label="Filter entrances"
          >
            {[
              { id: 'all', label: 'All' },
              { id: 'eligible', label: 'For my pass' },
              { id: 'accessible', label: 'Step-free' },
              { id: 'fast', label: 'Short wait' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilter(tab.id)}
                aria-pressed={filter === tab.id}
                className={`min-h-[44px] rounded-md px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer ${
                  filter === tab.id
                    ? 'bg-[#142D25] text-white'
                    : 'text-[#46534D] hover:bg-[#F2F4F0]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {visibleGates.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#CBD2CC] bg-white p-8 text-center">
            <p className="font-display text-base font-bold text-[#18221D]">
              No entrances match this filter
            </p>
            <p className="mt-1 text-sm text-[#46534D]">
              Show all entrances to compare availability and directions.
            </p>
            <button
              type="button"
              onClick={() => setFilter('all')}
              className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              <RotateCcw className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
              Show all entrances
            </button>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {visibleGates.map((gate) => {
              const isRecommended = recGate && gate.id === recGate.id;
              return (
                <article
                  key={gate.id}
                  className={`rounded-xl border bg-white p-5 ${
                    isRecommended
                      ? 'border-[#142D25] ring-1 ring-[#142D25]/10'
                      : 'border-[#E3E6E1]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div
                        className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-lg ${
                          isRecommended
                            ? 'bg-[#142D25] text-[#B9F34D]'
                            : 'bg-[#F2F4F0] text-[#142D25]'
                        }`}
                      >
                        <DoorOpen className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="font-display text-base font-bold text-[#18221D]">
                            {gate.name}
                          </h3>
                          {isRecommended ? (
                            <span className="rounded-full bg-[#B9F34D] px-2.5 py-0.5 text-xs font-bold text-[#142D25]">
                              Recommended
                            </span>
                          ) : null}
                        </div>
                        <p className="text-xs text-[#46534D]">
                          {gate.zone} · Status: {gate.operating_status}
                        </p>
                      </div>
                    </div>
                    <StatusPill
                      label={gate.is_stale ? 'Stale Telemetry' : gate.friendly_congestion_label}
                      tone={gate.is_stale ? 'moderate' : getToneFromCongestion(gate.congestion_level)}
                    />
                  </div>

                  <div className="mt-4 grid grid-cols-3 gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3">
                    <div>
                      <span className="flex items-center gap-1 text-xs text-[#46534D]">
                        <Clock className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                        Estimated Wait
                      </span>
                      <span className="font-display text-base font-bold text-[#142D25]">
                        {gate.is_stale ? `Stale (${gate.wait_display})` : gate.wait_display}
                      </span>
                    </div>
                    <div>
                      <span className="block text-xs text-[#46534D]">Queue Length</span>
                      <span className="font-display text-base font-bold text-[#18221D]">
                        {gate.effective_queue_length} guests
                      </span>
                    </div>
                    <div>
                      <span className="block text-xs text-[#46534D]">Open Counters</span>
                      <span className="font-display text-sm font-bold text-[#18221D]">
                        {gate.open_counters} of {gate.total_counters}
                      </span>
                    </div>
                  </div>

                  <div className="mt-3 space-y-1.5 text-xs text-[#46534D]">
                    <p className="flex items-center gap-1.5">
                      <CheckCircle2
                        className={`h-4 w-4 shrink-0 ${
                          gate.is_eligible && gate.is_available
                            ? 'text-[#142D25]'
                            : 'text-[#7A2A18]'
                        }`}
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      <span>{gate.eligibility_reason}</span>
                    </p>
                    <p className="flex items-center gap-1.5">
                      <Accessibility
                        className="h-4 w-4 shrink-0 text-[#142D25]"
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      <span>
                        {gate.is_accessible ? 'Step-free accessible: ' : 'Standard entry: '}
                        {gate.accessibility_detail}
                      </span>
                    </p>
                    <p className="flex items-center gap-1.5">
                      <MapPin
                        className="h-4 w-4 shrink-0 text-[#142D25]"
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      <span>{gate.directions}</span>
                    </p>
                    <p className="text-[11px] text-[#526059]">
                      Last updated: {formatIstTimestamp(gate.last_telemetry_at)} (
                      {gate.is_stale ? 'Delayed' : 'Recent'} · Simulated estimate)
                    </p>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* Digital Pass Verification */}
      <TicketValidationCard
        validation={selectedVenue.gateFlow.ticketValidation}
        venueName={selectedVenue.name}
      />

      {/* Pre-Entry Security & Bag-Rule Guide */}
      <SecurityBagGuide venueId={selectedVenue.id} venueName={selectedVenue.name} />

      {/* Expandable Queue Forecast Outlook (Advanced details tucked cleanly away) */}
      <section className="rounded-xl border border-[#E3E6E1] bg-white">
        <button
          type="button"
          onClick={() => setShowAdvancedForecast((prev) => !prev)}
          aria-expanded={showAdvancedForecast}
          className="flex min-h-[52px] w-full items-center justify-between gap-3 px-5 py-3.5 text-left cursor-pointer hover:bg-[#FAFAF7]"
        >
          <span className="flex items-center gap-2.5">
            <TrendingUp className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
            <span className="font-display text-sm font-bold text-[#18221D]">
              Detailed Queue Outlook (5, 15 &amp; 30-Min Estimates · Simulated)
            </span>
          </span>
          {showAdvancedForecast ? (
            <ChevronUp className="h-5 w-5 text-[#46534D]" strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <ChevronDown className="h-5 w-5 text-[#46534D]" strokeWidth={1.75} aria-hidden="true" />
          )}
        </button>

        {showAdvancedForecast ? (
          <div className="space-y-4 border-t border-[#E3E6E1] p-5">
            <p className="text-xs text-[#46534D]">
              Deterministic queue-balance projections comparing current queues against 5, 15, and 30-minute horizons. These are mathematical estimates from simulated demo telemetry, not real-world sensors or machine learning.
            </p>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={forecastChartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E3E6E1" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: '#46534D', fontSize: 12 }} />
                  <YAxis tick={{ fill: '#46534D', fontSize: 12 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="now" name="Current Queue" fill="#142D25" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="in15m" name="15m Est. Queue" fill="#639A30" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="in30m" name="30m Est. Queue" fill="#B9F34D" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : null}
      </section>

      <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-xs text-[#46534D]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
        <p>
          Queue lengths, waiting times, and forecasts shown here are simulated demonstration estimates backed by Neon PostgreSQL, not live physical turnstile sensors.
        </p>
      </div>
    </div>
  );
}
