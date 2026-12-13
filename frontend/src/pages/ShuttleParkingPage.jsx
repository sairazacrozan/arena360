import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Accessibility,
  AlertTriangle,
  Bus,
  Car,
  CheckCircle2,
  Clock,
  Compass,
  Info,
  KeyRound,
  MapPin,
  Minus,
  Navigation,
  Plus,
  RefreshCw,
  Ticket,
  XCircle,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import StatusPill from '../components/StatusPill';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useRealtime, useRealtimeEvents } from '../hooks/useRealtime';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';

function makeIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `sh-${crypto.randomUUID()}`;
  }
  return `sh-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function formatIstTimestamp(iso) {
  if (!iso) return 'Recently updated';
  try {
    return (
      new Intl.DateTimeFormat('en-IN', {
        hour: '2-digit',
        minute: '2-digit',
        timeZone: 'Asia/Kolkata',
      }).format(new Date(iso)) + ' IST'
    );
  } catch {
    return 'Recently updated';
  }
}

function getShuttleTone(status) {
  if (status === 'Available') return 'optimal';
  if (status === 'Filling Fast') return 'moderate';
  if (status === 'Full' || status === 'Departed' || status === 'Cancelled' || status === 'Unavailable') {
    return 'attention';
  }
  return 'normal';
}

function getParkingTone(status) {
  if (status === 'Open') return 'optimal';
  if (status === 'Filling Fast') return 'moderate';
  if (status === 'Full' || status === 'Closed') return 'attention';
  return 'normal';
}

function getReservationTone(status) {
  if (status === 'Reserved') return 'optimal';
  if (status === 'Cancelled') return 'attention';
  return 'normal';
}

export default function ShuttleParkingPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const { selectedVenue } = useVenue();
  const venueId = selectedVenue.id;
  const userRole = user?.role || null;

  const [shuttlesData, setShuttlesData] = useState(null);
  const [parkingData, setParkingData] = useState(null);
  const [recommendations, setRecommendations] = useState(null);
  const [reservations, setReservations] = useState([]);
  const [visitorTicket, setVisitorTicket] = useState(null);

  const [requireAccessible, setRequireAccessible] = useState(false);
  const [selectedShuttleIdByVenue, setSelectedShuttleIdByVenue] = useState({});
  const [seatsCount, setSeatsCount] = useState(1);
  const [reservationNote, setReservationNote] = useState('');
  const [checkoutIdemKey, setCheckoutIdemKey] = useState(() => makeIdempotencyKey());

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [issuingPass, setIssuingPass] = useState(false);
  const [passNotice, setPassNotice] = useState('');
  const [actionError, setActionError] = useState('');
  const [confirmedReservation, setConfirmedReservation] = useState(null);
  const [cancellingId, setCancellingId] = useState('');

  const { isLive } = useRealtime();

  const loadTransportData = useCallback(
    async ({ silent = false } = {}) => {
      if (!venueId) return;
      if (!silent) {
        setLoading(true);
      }
      setErrorMessage('');
      try {
        let resolvedTicketId = null;
        if (isAuthenticated && accessToken && userRole === 'visitor') {
          try {
            const passes = await apiClient.listTickets(accessToken, venueId);
            if (Array.isArray(passes) && passes.length > 0) {
              const validPass = passes.find((p) => p.is_currently_valid !== false) || null;
              setVisitorTicket(validPass || passes[0]);
              resolvedTicketId = validPass ? validPass.id : null;
            } else {
              setVisitorTicket(null);
            }
          } catch {
            setVisitorTicket(null);
          }
        } else {
          setVisitorTicket(null);
        }

        const [shuttlesResp, parkingResp, recsResp] = await Promise.all([
          apiClient.getVenueShuttles(venueId),
          apiClient.getVenueParking(venueId),
          apiClient.getTransportRecommendations(
            venueId,
            { ticketId: resolvedTicketId, requireAccessible },
            accessToken
          ),
        ]);

        setShuttlesData(shuttlesResp);
        setParkingData(parkingResp);
        setRecommendations(recsResp);

        if (isAuthenticated && accessToken) {
          try {
            const resList = await apiClient.listShuttleReservations(venueId, accessToken);
            setReservations(Array.isArray(resList) ? resList : []);
          } catch (resErr) {
            if (resErr?.status === 401) {
              handleUnauthorized();
              return;
            }
            setReservations([]);
          }
        } else {
          setReservations([]);
        }
      } catch (err) {
        if (err?.status === 401) {
          handleUnauthorized();
          return;
        }
        setErrorMessage(
          err?.message || 'Unable to load shuttle schedules and parking details right now.'
        );
      } finally {
        if (!silent) {
          setLoading(false);
        }
      }
    },
    [venueId, isAuthenticated, accessToken, userRole, requireAccessible, handleUnauthorized]
  );

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadTransportData();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadTransportData]);

  useRealtimeEvents(
    [
      'shuttle.availability_changed',
      'shuttle.reservation_created',
      'shuttle.reservation_cancelled',
      'parking.occupancy_changed',
      'gate.telemetry_updated',
    ],
    () => {
      loadTransportData({ silent: true });
    }
  );

  useEffect(() => {
    if (isLive) return undefined;
    const pollTimer = window.setInterval(() => {
      loadTransportData({ silent: true });
    }, 12000);
    return () => window.clearInterval(pollTimer);
  }, [isLive, loadTransportData]);

  const shuttles = useMemo(() => shuttlesData?.shuttles || [], [shuttlesData]);
  const parkingLocations = useMemo(
    () => parkingData?.parking_locations || [],
    [parkingData]
  );

  const recommendedShuttleId = recommendations?.recommended_shuttle?.shuttle?.id || null;
  const recommendedParkingId = recommendations?.recommended_parking?.parking?.id || null;

  const selectedShuttleId = useMemo(() => {
    const explicit = selectedShuttleIdByVenue[venueId];
    if (explicit && shuttles.some((s) => s.id === explicit)) return explicit;
    if (recommendedShuttleId && shuttles.some((s) => s.id === recommendedShuttleId)) {
      return recommendedShuttleId;
    }
    return shuttles[0]?.id || '';
  }, [selectedShuttleIdByVenue, venueId, shuttles, recommendedShuttleId]);

  const selectedShuttle = useMemo(
    () => shuttles.find((s) => s.id === selectedShuttleId) || shuttles[0] || null,
    [shuttles, selectedShuttleId]
  );

  const maxReservableSeats = selectedShuttle
    ? Math.max(1, Math.min(6, selectedShuttle.seats_remaining || 1))
    : 1;
  const effectiveSeats = Math.min(seatsCount, maxReservableSeats);

  const handleSelectShuttle = (shuttleId) => {
    setSelectedShuttleIdByVenue((prev) => ({ ...prev, [venueId]: shuttleId }));
    setSeatsCount(1);
    setActionError('');
    setCheckoutIdemKey(makeIdempotencyKey());
  };

  const hasEligiblePass = Boolean(
    recommendations
      ? recommendations.has_eligible_pass
      : isAuthenticated && userRole === 'visitor' && visitorTicket?.is_currently_valid
  );
  const needsVenuePass = Boolean(
    isAuthenticated &&
      userRole === 'visitor' &&
      !loading &&
      !hasEligiblePass
  );

  const handleGetDemoPass = async () => {
    if (!isAuthenticated || !accessToken || issuingPass) return;
    setIssuingPass(true);
    setActionError('');
    setPassNotice('');
    try {
      const issued = await apiClient.issueDemoPass(
        accessToken,
        venueId,
        requireAccessible
      );
      setVisitorTicket(issued);
      setPassNotice(
        `Demo venue pass (${issued.pass_code}) added for ${selectedVenue.name}. You can now reserve shuttle seats.`
      );
      await loadTransportData();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Unable to obtain a demonstration venue pass right now.');
    } finally {
      setIssuingPass(false);
    }
  };

  const handleReserveSeats = async () => {
    if (!selectedShuttle || !isAuthenticated || !accessToken || submitting || !hasEligiblePass) {
      return;
    }
    setSubmitting(true);
    setActionError('');
    try {
      const created = await apiClient.createShuttleReservation(
        {
          venue_id: venueId,
          shuttle_id: selectedShuttle.id,
          seats_reserved: effectiveSeats,
          requires_accessible: requireAccessible,
          notes: reservationNote.trim(),
          idempotency_key: checkoutIdemKey,
        },
        accessToken,
        checkoutIdemKey
      );
      setConfirmedReservation(created);
      setReservationNote('');
      setSeatsCount(1);
      setCheckoutIdemKey(makeIdempotencyKey());
      await loadTransportData();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Unable to reserve seats right now. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelReservation = async (reservationId) => {
    if (!isAuthenticated || !accessToken || cancellingId) return;
    setCancellingId(reservationId);
    setActionError('');
    try {
      const updated = await apiClient.cancelShuttleReservation(reservationId, accessToken);
      if (confirmedReservation?.id === reservationId) {
        setConfirmedReservation(updated);
      }
      await loadTransportData();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Could not cancel this reservation.');
    } finally {
      setCancellingId('');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Shuttle & Parking"
        subtitle={`Smart arrival, return shuttles, and parking guidance for ${selectedVenue.name}.`}
        action={
          <button
            type="button"
            onClick={loadTransportData}
            disabled={loading}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-4 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh
          </button>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <VenueSelector compact />

        <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-lg border border-[#E3E6E1] bg-white px-3.5 py-2 text-xs font-semibold text-[#18221D]">
          <input
            type="checkbox"
            checked={requireAccessible}
            onChange={(e) => setRequireAccessible(e.target.checked)}
            className="h-4 w-4 accent-[#142D25]"
          />
          <Accessibility className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
          <span>Step-free accessible options only</span>
        </label>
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
            onClick={loadTransportData}
            className="min-h-[40px] rounded-lg bg-[#7A2A18] px-3.5 py-1.5 text-xs font-semibold text-white cursor-pointer"
          >
            Try again
          </button>
        </div>
      ) : null}

      {/* Smart GateFlow-Aware Transport Recommendation Summary */}
      {recommendations ? (
        <section
          aria-label="Recommended shuttle and parking guidance"
          className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white"
        >
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#B9F34D]">
                <Compass className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                <span>Smart Arrival &amp; Departure Guidance</span>
                {recommendations.gate_name ? (
                  <span className="rounded-full bg-[#1F4237] px-2.5 py-0.5 text-[11px] font-semibold normal-case text-[#DCE6E1]">
                    Matched to {recommendations.gate_name}
                    {recommendations.gate_wait_minutes != null
                      ? ` (~${Math.round(recommendations.gate_wait_minutes)} min queue)`
                      : ''}
                  </span>
                ) : null}
                {visitorTicket ? (
                  <span className="rounded-full bg-[#B9F34D] px-2.5 py-0.5 text-[11px] font-bold normal-case text-[#142D25]">
                    Pass: {visitorTicket.pass_code}
                  </span>
                ) : null}
              </div>

              <div className="grid gap-3 pt-1 md:grid-cols-2">
                <div className="rounded-lg border border-[#25473C] bg-[#19382E] p-3.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#B9F34D]">
                    Best Shuttle Option
                  </p>
                  <p className="mt-1 font-display text-base font-bold text-white">
                    {recommendations.recommended_shuttle
                      ? recommendations.recommended_shuttle.shuttle.route_name
                      : 'No matching shuttle available'}
                  </p>
                  <p className="mt-1 text-xs leading-relaxed text-[#DCE6E1]">
                    {recommendations.shuttle_guidance}
                  </p>
                </div>

                <div className="rounded-lg border border-[#25473C] bg-[#19382E] p-3.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#B9F34D]">
                    Best Parking Area (Simulated Occupancy)
                  </p>
                  <p className="mt-1 font-display text-base font-bold text-white">
                    {recommendations.recommended_parking
                      ? recommendations.recommended_parking.parking.zone_name
                      : 'No open parking area found'}
                  </p>
                  <p className="mt-1 text-xs leading-relaxed text-[#DCE6E1]">
                    {recommendations.parking_guidance}
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>
      ) : null}

      {passNotice ? (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#C9DEC3] bg-[#F1FCE0] p-4 text-xs text-[#142D25]"
        >
          <span className="inline-flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            {passNotice}
          </span>
          <Link to="/tickets" className="font-bold underline">
            View My Passes
          </Link>
        </div>
      ) : null}

      {needsVenuePass ? (
        <section
          aria-label="Plan your visit and get a venue pass"
          className="flex flex-col gap-3 rounded-xl border border-[#E6D5A7] bg-[#FDF9EC] p-4 text-xs text-[#5C4612] sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="space-y-1">
            <p className="font-display text-sm font-bold text-[#18221D]">
              Plan your visit to {selectedVenue.name}
            </p>
            <p className="leading-relaxed">
              {recommendations?.eligibility_message ||
                `You don't have an eligible pass for ${selectedVenue.name} yet.`}{' '}
              Get a free demonstration venue pass (not a real purchased admission ticket) to reserve shuttles and personalize GateFlow directions.
            </p>
          </div>
          <button
            type="button"
            onClick={handleGetDemoPass}
            disabled={issuingPass}
            className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-bold text-white hover:bg-[#1C3D32] cursor-pointer disabled:opacity-60"
          >
            <Ticket className="h-4 w-4 text-[#B9F34D]" aria-hidden="true" />
            {issuingPass ? 'Issuing demo pass...' : 'Get a venue pass'}
          </button>
        </section>
      ) : null}

      {confirmedReservation && confirmedReservation.status === 'Reserved' ? (
        <section
          role="status"
          aria-live="polite"
          className="rounded-xl border border-[#C9DEC3] bg-[#F1FCE0] p-5 text-[#142D25]"
        >
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Shuttle Seats Confirmed · {confirmedReservation.reservation_reference}
              </div>
              <h2 className="font-display text-lg font-bold">
                {confirmedReservation.route_name} ({confirmedReservation.seats_reserved}{' '}
                {confirmedReservation.seats_reserved === 1 ? 'seat' : 'seats'})
              </h2>
              <p className="text-xs text-[#2E463C]">
                {confirmedReservation.departure_ist_label} · {confirmedReservation.bay} ·{' '}
                {confirmedReservation.status_message}
              </p>
            </div>
            {confirmedReservation.can_cancel ? (
              <button
                type="button"
                disabled={cancellingId === confirmedReservation.id}
                onClick={() => handleCancelReservation(confirmedReservation.id)}
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-[#142D25] bg-white px-4 py-2 text-xs font-semibold text-[#142D25] hover:bg-[#FAFAF7] cursor-pointer disabled:opacity-60"
              >
                <XCircle className="h-4 w-4" aria-hidden="true" />
                {cancellingId === confirmedReservation.id ? 'Cancelling...' : 'Cancel Reservation'}
              </button>
            ) : null}
          </div>
        </section>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Shuttles & Seat Reservation */}
        <section className="space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display text-lg font-bold text-[#18221D]">
                Available Shuttles
              </h2>
              <p className="text-xs text-[#526059]">
                Select a shuttle route to view stops and reserve seats
              </p>
            </div>
            <span className="text-xs font-medium text-[#526059]">
              {shuttles.length} routes
            </span>
          </div>

          {loading && shuttles.length === 0 ? (
            <div className="rounded-xl border border-[#E3E6E1] bg-white p-6 text-sm text-[#46534D]">
              Loading shuttle routes...
            </div>
          ) : shuttles.length === 0 ? (
            <div className="rounded-xl border border-[#E3E6E1] bg-white p-6 text-sm text-[#46534D]">
              No shuttle routes are listed for {selectedVenue.name} yet.
            </div>
          ) : (
            <div className="space-y-3">
              {shuttles.map((shuttle) => {
                const isSelected = selectedShuttle?.id === shuttle.id;
                const isRecommended = shuttle.id === recommendedShuttleId;
                return (
                  <button
                    key={shuttle.id}
                    type="button"
                    onClick={() => handleSelectShuttle(shuttle.id)}
                    className={`w-full rounded-xl border p-4 text-left transition-colors cursor-pointer ${
                      isSelected
                        ? 'border-[#142D25] bg-white ring-1 ring-[#142D25]/20'
                        : 'border-[#E3E6E1] bg-white hover:bg-[#FAFAF7]'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="flex items-start gap-2.5">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F2F4F0] text-[#142D25]">
                          <Bus className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                        </div>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-display text-base font-bold text-[#18221D]">
                              {shuttle.route_name}
                            </h3>
                            {isRecommended ? (
                              <span className="rounded-full bg-[#B9F34D] px-2.5 py-0.5 text-[11px] font-bold text-[#142D25]">
                                Recommended
                              </span>
                            ) : null}
                          </div>
                          <p className="mt-0.5 text-xs text-[#46534D]">
                            Pickup: <strong>{shuttle.pickup_location}</strong> → Drop-off:{' '}
                            <strong>{shuttle.dropoff_location}</strong>
                          </p>
                        </div>
                      </div>
                      <StatusPill label={shuttle.status} tone={getShuttleTone(shuttle.status)} />
                    </div>

                    <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-[#46534D]">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                        Departs: <strong className="text-[#18221D]">{shuttle.departure_ist_label}</strong>
                      </span>
                      {shuttle.arrival_ist_label ? (
                        <span>Est. arrival: {shuttle.arrival_ist_label}</span>
                      ) : null}
                      <span>Ride: ~{shuttle.duration_mins} mins</span>
                      <span>
                        <strong className="font-semibold text-[#18221D]">
                          {shuttle.seats_remaining}
                        </strong>{' '}
                        of {shuttle.capacity} seats left
                      </span>
                      {shuttle.is_accessible ? (
                        <span className="inline-flex items-center gap-1 rounded bg-[#F1FCE0] px-2 py-0.5 font-semibold text-[#142D25]">
                          <Accessibility className="h-3.5 w-3.5" aria-hidden="true" />
                          Step-free accessible
                        </span>
                      ) : null}
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {/* Reservation Action Panel */}
          {selectedShuttle ? (
            <div className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E3E6E1] pb-3">
                <div>
                  <p className="text-xs font-medium text-[#526059]">Selected Route</p>
                  <h3 className="font-display text-base font-bold text-[#18221D]">
                    {selectedShuttle.route_name}
                  </h3>
                  <p className="text-xs text-[#46534D]">
                    {selectedShuttle.bay} · {selectedShuttle.departure_ist_label} ·{' '}
                    {selectedShuttle.accessibility_detail}
                  </p>
                </div>
                <StatusPill
                  label={
                    selectedShuttle.is_bookable
                      ? `${selectedShuttle.seats_remaining} seats open`
                      : selectedShuttle.status
                  }
                  tone={getShuttleTone(selectedShuttle.status)}
                />
              </div>

              {actionError ? (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] p-3 text-xs text-[#7A2A18]"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{actionError}</span>
                </div>
              ) : null}

              {!selectedShuttle.is_bookable ? (
                <div className="rounded-lg border border-[#E6D5A7] bg-[#FDF9EC] p-3.5 text-xs text-[#5C4612]">
                  <p className="font-semibold">
                    {selectedShuttle.unavailable_reason ||
                      'This shuttle cannot accept new reservations right now.'}
                  </p>
                  {recommendations?.recommended_shuttle &&
                  recommendations.recommended_shuttle.shuttle.id !== selectedShuttle.id ? (
                    <button
                      type="button"
                      onClick={() =>
                        handleSelectShuttle(recommendations.recommended_shuttle.shuttle.id)
                      }
                      className="mt-2 inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-[#142D25] px-3 py-1.5 font-semibold text-white cursor-pointer"
                    >
                      Switch to {recommendations.recommended_shuttle.shuttle.route_name}
                    </button>
                  ) : null}
                </div>
              ) : authStatus === 'checking' && !isAuthenticated ? (
                <p className="text-xs text-[#46534D]">Checking your session...</p>
              ) : !isAuthenticated ? (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5">
                  <div className="flex items-center gap-2 text-xs text-[#46534D]">
                    <KeyRound className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
                    <span>Sign in with your visitor account to reserve shuttle seats.</span>
                  </div>
                  <Link
                    to="/login?redirect=/shuttle-parking"
                    className="inline-flex min-h-[44px] items-center rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white"
                  >
                    Sign in to Reserve
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-4">
                    <div>
                      <span className="block text-xs font-semibold text-[#18221D]">
                        Number of seats
                      </span>
                      <span className="text-[11px] text-[#526059]">
                        Up to {maxReservableSeats} seats per booking
                      </span>
                    </div>

                    <div className="inline-flex items-center gap-2 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-1">
                      <button
                        type="button"
                        aria-label="Decrease seats"
                        disabled={effectiveSeats <= 1 || submitting}
                        onClick={() => setSeatsCount((prev) => Math.max(1, prev - 1))}
                        className="flex h-11 w-11 items-center justify-center rounded-md border border-[#E3E6E1] bg-white text-[#18221D] cursor-pointer disabled:opacity-40"
                      >
                        <Minus className="h-4 w-4" aria-hidden="true" />
                      </button>
                      <span className="min-w-[2rem] text-center text-sm font-bold text-[#18221D]">
                        {effectiveSeats}
                      </span>
                      <button
                        type="button"
                        aria-label="Increase seats"
                        disabled={effectiveSeats >= maxReservableSeats || submitting}
                        onClick={() =>
                          setSeatsCount((prev) => Math.min(maxReservableSeats, prev + 1))
                        }
                        className="flex h-11 w-11 items-center justify-center rounded-md bg-[#142D25] text-white cursor-pointer disabled:opacity-40"
                      >
                        <Plus className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="shuttle-note"
                      className="block text-xs font-semibold text-[#18221D]"
                    >
                      Optional boarding note
                    </label>
                    <input
                      id="shuttle-note"
                      type="text"
                      maxLength={240}
                      value={reservationNote}
                      onChange={(e) => setReservationNote(e.target.value)}
                      placeholder="e.g. Travelling with stroller or family group"
                      className="mt-1 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3 text-sm text-[#18221D] focus:border-[#142D25] focus:bg-white focus:outline-none"
                    />
                  </div>

                  {needsVenuePass ? (
                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E6D5A7] bg-[#FDF9EC] p-3 text-xs text-[#5C4612]">
                      <span>
                        {recommendations?.eligibility_message ||
                          `A valid pass for ${selectedVenue.name} is required before reserving seats.`}
                      </span>
                      <button
                        type="button"
                        onClick={handleGetDemoPass}
                        disabled={issuingPass}
                        className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-[#142D25] px-3 py-1.5 font-semibold text-white cursor-pointer disabled:opacity-60"
                      >
                        <Ticket className="h-3.5 w-3.5 text-[#B9F34D]" aria-hidden="true" />
                        {issuingPass ? 'Issuing...' : 'Get a venue pass'}
                      </button>
                    </div>
                  ) : null}

                  <button
                    type="button"
                    disabled={!hasEligiblePass || submitting || !selectedShuttle.is_bookable}
                    onClick={handleReserveSeats}
                    className={`inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-lg px-5 py-2.5 text-sm font-bold ${
                      !hasEligiblePass || submitting || !selectedShuttle.is_bookable
                        ? 'border border-[#D8DED9] bg-[#F2F4F0] text-[#5B6862] cursor-not-allowed'
                        : 'bg-[#142D25] text-white hover:bg-[#1C3D32] cursor-pointer'
                    }`}
                  >
                    <Bus className={`h-4 w-4 ${hasEligiblePass ? 'text-[#B9F34D]' : 'text-[#5B6862]'}`} aria-hidden="true" />
                    {submitting
                      ? 'Reserving seats...'
                      : !hasEligiblePass
                        ? 'Get a venue pass to reserve'
                        : `Reserve ${effectiveSeats} ${effectiveSeats === 1 ? 'Seat' : 'Seats'}`}
                  </button>
                </div>
              )}
            </div>
          ) : null}

          {/* Visitor Reservation History */}
          <div className="space-y-3 rounded-xl border border-[#E3E6E1] bg-white p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Ticket className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
                <h2 className="font-display text-base font-bold text-[#18221D]">
                  My Shuttle Reservations
                </h2>
              </div>
              <span className="text-xs text-[#526059]">
                {isAuthenticated ? `${reservations.length} at ${selectedVenue.name}` : 'Sign in required'}
              </span>
            </div>

            {!isAuthenticated ? (
              <p className="text-xs text-[#46534D]">
                Sign in to view your confirmed shuttle bookings and cancel upcoming rides if your plans change.
              </p>
            ) : reservations.length === 0 ? (
              <p className="text-xs text-[#46534D]">
                You do not have any shuttle reservations at {selectedVenue.name} yet.
              </p>
            ) : (
              <div className="space-y-2.5">
                {reservations.map((res) => (
                  <div
                    key={res.id}
                    className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 text-xs"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-[#18221D]">
                          {res.route_name} · {res.seats_reserved}{' '}
                          {res.seats_reserved === 1 ? 'seat' : 'seats'}
                        </p>
                        <p className="mt-0.5 text-[#46534D]">
                          Ref: <strong>{res.reservation_reference}</strong> ·{' '}
                          {res.departure_ist_label} · {res.bay}
                        </p>
                      </div>
                      <StatusPill label={res.status} tone={getReservationTone(res.status)} />
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11px] text-[#526059]">{res.status_message}</span>
                      {res.can_cancel ? (
                        <button
                          type="button"
                          disabled={cancellingId === res.id}
                          onClick={() => handleCancelReservation(res.id)}
                          className="inline-flex min-h-[38px] items-center gap-1 rounded-lg border border-[#E8C5BA] bg-white px-3 py-1.5 text-xs font-semibold text-[#7A2A18] hover:bg-[#FDF3F0] cursor-pointer disabled:opacity-60"
                        >
                          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                          {cancellingId === res.id ? 'Cancelling...' : 'Cancel reservation'}
                        </button>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Smart Parking Areas */}
        <section className="space-y-4 lg:col-span-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display text-lg font-bold text-[#18221D]">
                Parking Areas
              </h2>
              <p className="text-xs text-[#526059]">
                Simulated availability &amp; walking time to entrances
              </p>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full border border-[#E3E6E1] bg-white px-2.5 py-1 text-[11px] font-medium text-[#46534D]">
              <Car className="h-3.5 w-3.5 text-[#142D25]" aria-hidden="true" />
              Simulated
            </span>
          </div>

          {loading && parkingLocations.length === 0 ? (
            <div className="rounded-xl border border-[#E3E6E1] bg-white p-6 text-sm text-[#46534D]">
              Loading parking availability...
            </div>
          ) : parkingLocations.length === 0 ? (
            <div className="rounded-xl border border-[#E3E6E1] bg-white p-6 text-sm text-[#46534D]">
              No parking zones configured for {selectedVenue.name}.
            </div>
          ) : (
            <div className="space-y-3">
              {parkingLocations.map((zone) => {
                const isRecommended = zone.id === recommendedParkingId;
                return (
                  <article
                    key={zone.id}
                    className={`rounded-xl border bg-white p-4 ${
                      isRecommended ? 'border-[#142D25] ring-1 ring-[#142D25]/15' : 'border-[#E3E6E1]'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="font-display text-sm font-bold text-[#18221D]">
                            {zone.zone_name}
                          </h3>
                          {isRecommended ? (
                            <span className="rounded-full bg-[#B9F34D] px-2 py-0.5 text-[10px] font-bold text-[#142D25]">
                              Recommended
                            </span>
                          ) : null}
                          {zone.is_sample_user_pin ? (
                            <span className="rounded-full border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[10px] font-semibold text-[#46534D]">
                              Sample Pin
                            </span>
                          ) : null}
                        </div>
                        <p className="mt-0.5 text-xs text-[#526059]">{zone.bay_label}</p>
                      </div>
                      <StatusPill
                        label={zone.operating_status}
                        tone={getParkingTone(zone.operating_status)}
                      />
                    </div>

                    {/* Occupancy bar & count */}
                    <div className="mt-3 space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-semibold text-[#18221D]">
                          ~{zone.available_spaces} of {zone.total_spaces} spaces open
                        </span>
                        <span className="text-[#526059]">
                          {zone.occupancy_percent}% full (Simulated)
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-[#F2F4F0]">
                        <div
                          className={`h-full rounded-full ${
                            zone.occupancy_percent >= 85 ? 'bg-[#B45309]' : 'bg-[#142D25]'
                          }`}
                          style={{ width: `${Math.min(100, Math.max(0, zone.occupancy_percent))}%` }}
                        />
                      </div>
                    </div>

                    <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-[#46534D]">
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                        ~{zone.walking_time_mins} min walk ({zone.distance_meters}m)
                        {zone.nearest_gate_name ? ` to ${zone.nearest_gate_name}` : ''}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Accessibility className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                        {zone.accessible_available_spaces}/{zone.accessible_total_spaces} accessible bays open
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Navigation className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                        {zone.exit_route}
                      </span>
                    </div>

                    <p className="mt-2 text-[11px] text-[#526059]">
                      {zone.walk_note} · Updated {formatIstTimestamp(zone.updated_at)}
                      {zone.is_stale ? ' · Stale update' : ''}
                    </p>
                  </article>
                );
              })}
            </div>
          )}

          <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-xs text-[#46534D]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
            <p>
              {parkingData?.occupancy_notice ||
                'Simulated parking occupancy (demo records). Parking spaces are informational only and cannot be reserved.'}
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
