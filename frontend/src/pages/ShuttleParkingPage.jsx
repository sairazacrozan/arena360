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

  // Find My Car — Personal Parking Pin state
  const [savedPin, setSavedPin] = useState(null);
  const [isEditingPin, setIsEditingPin] = useState(false);
  const [pinLocationId, setPinLocationId] = useState('');
  const [pinAreaLabel, setPinAreaLabel] = useState('');
  const [pinFloor, setPinFloor] = useState('');
  const [pinZone, setPinZone] = useState('');
  const [pinSlot, setPinSlot] = useState('');
  const [pinNotes, setPinNotes] = useState('');
  const [pinCoords, setPinCoords] = useState(null);
  const [pinStatusMsg, setPinStatusMsg] = useState('');
  const [pinErrorMsg, setPinErrorMsg] = useState('');
  const [savingPin, setSavingPin] = useState(false);
  const [locatingGps, setLocatingGps] = useState(false);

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
            const [resList, pinResp] = await Promise.all([
              apiClient.listShuttleReservations(venueId, accessToken),
              apiClient.getMyParkingPin(venueId, accessToken).catch(() => null),
            ]);
            setReservations(Array.isArray(resList) ? resList : []);
            setSavedPin(pinResp || null);
          } catch (resErr) {
            if (resErr?.status === 401) {
              handleUnauthorized();
              return;
            }
            setReservations([]);
            setSavedPin(null);
          }
        } else {
          setReservations([]);
          setSavedPin(null);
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

  const resolvedPinLocationId = useMemo(() => {
    if (pinLocationId === '__custom__') return '';
    if (pinLocationId && parkingLocations.some((l) => l.id === pinLocationId)) {
      return pinLocationId;
    }
    return parkingLocations[0]?.id || '';
  }, [pinLocationId, parkingLocations]);

  const startEditingPin = () => {
    if (savedPin) {
      setPinLocationId(savedPin.parking_location_id || '__custom__');
      setPinAreaLabel(savedPin.area_label || '');
      setPinFloor(savedPin.floor_level || '');
      setPinZone(savedPin.zone_label || '');
      setPinSlot(savedPin.slot_number || '');
      setPinNotes(savedPin.notes || '');
      setPinCoords(
        savedPin.has_gps_coordinates
          ? {
              latitude: savedPin.latitude,
              longitude: savedPin.longitude,
              accuracy: savedPin.gps_accuracy_meters,
            }
          : null
      );
    }
    setIsEditingPin(true);
  };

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

  const handleCaptureGps = () => {
    setPinErrorMsg('');
    setPinStatusMsg('');
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setPinErrorMsg(
        'Browser GPS is unavailable here. You can still save your floor, zone, and slot manually.'
      );
      return;
    }
    setLocatingGps(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setPinCoords({
          latitude: Number(pos.coords.latitude.toFixed(6)),
          longitude: Number(pos.coords.longitude.toFixed(6)),
          accuracy: Number((pos.coords.accuracy || 0).toFixed(1)),
        });
        setPinStatusMsg('GPS coordinates captured. Click Save Car Pin to store them.');
        setLocatingGps(false);
      },
      () => {
        setPinErrorMsg(
          'Location permission was denied or timed out. No problem — enter your parking floor, zone, or slot manually.'
        );
        setLocatingGps(false);
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }
    );
  };

  const handleSaveParkingPin = async (e) => {
    e.preventDefault();
    if (!accessToken || savingPin) return;
    const chosenLot = parkingLocations.find((lot) => lot.id === resolvedPinLocationId);
    const resolvedArea = (
      pinLocationId === '__custom__' || !chosenLot
        ? pinAreaLabel
        : chosenLot.zone_name
    ).trim();
    if (!resolvedArea) {
      setPinErrorMsg('Please select or enter a parking area name.');
      return;
    }
    setSavingPin(true);
    setPinErrorMsg('');
    setPinStatusMsg('');
    try {
      const saved = await apiClient.saveMyParkingPin(
        venueId,
        {
          parking_location_id: resolvedPinLocationId || null,
          area_label: resolvedArea,
          floor_level: pinFloor.trim(),
          zone_label: pinZone.trim(),
          slot_number: pinSlot.trim(),
          notes: pinNotes.trim(),
          latitude: pinCoords ? pinCoords.latitude : null,
          longitude: pinCoords ? pinCoords.longitude : null,
          gps_accuracy_meters: pinCoords?.accuracy ?? null,
          location_source: pinCoords ? 'browser_gps' : 'manual',
        },
        accessToken
      );
      setSavedPin(saved);
      setIsEditingPin(false);
      setPinStatusMsg('Your parked car location is saved to your account for this venue.');
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setPinErrorMsg(err?.message || 'Unable to save parking pin right now.');
    } finally {
      setSavingPin(false);
    }
  };

  const handleDeleteParkingPin = async () => {
    if (!accessToken || savingPin) return;
    setSavingPin(true);
    setPinErrorMsg('');
    setPinStatusMsg('');
    try {
      await apiClient.deleteMyParkingPin(venueId, accessToken);
      setSavedPin(null);
      setIsEditingPin(false);
      setPinCoords(null);
      setPinFloor('');
      setPinZone('');
      setPinSlot('');
      setPinNotes('');
      setPinStatusMsg('Saved parking pin removed.');
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setPinErrorMsg(err?.message || 'Unable to remove parking pin.');
    } finally {
      setSavingPin(false);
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

          {/* Find My Car — Private Saved Parking Pin */}
          <div className="space-y-3 rounded-xl border border-[#E3E6E1] bg-white p-5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-display text-base font-bold text-[#18221D]">
                    Find My Car — Saved Parking Pin
                  </h3>
                  <span className="rounded border border-[#C9DEC3] bg-[#F1FCE0] px-2 py-0.5 text-[10px] font-semibold text-[#142D25]">
                    Personal Reminder (Not a reservation)
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-[#526059]">
                  Private to your account at {selectedVenue.name}. GPS is only captured if you click below.
                </p>
              </div>
            </div>

            {pinStatusMsg ? (
              <div
                role="status"
                className="rounded-lg border border-[#C9DEC3] bg-[#F1FCE0] px-3 py-2 text-xs font-medium text-[#142D25]"
              >
                {pinStatusMsg}
              </div>
            ) : null}

            {pinErrorMsg ? (
              <div
                role="alert"
                className="rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] px-3 py-2 text-xs text-[#7A2A18]"
              >
                {pinErrorMsg}
              </div>
            ) : null}

            {!isAuthenticated ? (
              <div className="rounded-lg border border-dashed border-[#D8DED9] bg-[#FAFAF7] p-4 text-xs text-[#46534D]">
                <p>Sign in to save your parked car floor, zone, slot, and optional GPS pin for this venue.</p>
                <Link
                  to="/login?redirect=/shuttle-parking"
                  className="mt-2.5 inline-flex min-h-[40px] items-center rounded-lg bg-[#142D25] px-3.5 py-1.5 font-semibold text-white"
                >
                  Sign in to save car pin
                </Link>
              </div>
            ) : savedPin && !isEditingPin ? (
              <div className="space-y-3 rounded-lg border border-[#C9DEC3] bg-[#FAFAF7] p-4 text-xs">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-display text-sm font-bold text-[#142D25]">
                      {savedPin.area_label}
                    </p>
                    <p className="mt-1 text-[#18221D]">
                      {[
                        savedPin.floor_level ? `Floor: ${savedPin.floor_level}` : null,
                        savedPin.zone_label ? `Zone: ${savedPin.zone_label}` : null,
                        savedPin.slot_number ? `Slot: ${savedPin.slot_number}` : null,
                      ]
                        .filter(Boolean)
                        .join(' · ') || 'Area saved'}
                    </p>
                    {savedPin.notes ? (
                      <p className="mt-1 text-[#46534D]">Note: {savedPin.notes}</p>
                    ) : null}
                    <p className="mt-1 text-[11px] text-[#526059]">
                      Saved {formatIstTimestamp(savedPin.updated_at)} ·{' '}
                      {savedPin.has_gps_coordinates
                        ? `GPS saved (${savedPin.latitude}, ${savedPin.longitude})`
                        : 'Manual location entry'}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {savedPin.maps_url ? (
                    <a
                      href={savedPin.maps_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-[#142D25] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#1E4337]"
                    >
                      <Navigation className="h-3.5 w-3.5 text-[#B9F34D]" aria-hidden="true" />
                      Open Map Directions
                    </a>
                  ) : null}
                  <button
                    type="button"
                    onClick={startEditingPin}
                    className="min-h-[40px] rounded-lg border border-[#D8DED9] bg-white px-3 py-1.5 font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer"
                  >
                    Edit pin
                  </button>
                  <button
                    type="button"
                    disabled={savingPin}
                    onClick={handleDeleteParkingPin}
                    className="min-h-[40px] rounded-lg border border-[#E8C5BA] bg-white px-3 py-1.5 font-semibold text-[#7A2A18] hover:bg-[#FDF3F0] cursor-pointer disabled:opacity-50"
                  >
                    Remove pin
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleSaveParkingPin} className="space-y-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-4 text-xs">
                <div>
                  <label htmlFor="car-pin-area" className="block font-semibold text-[#18221D]">
                    Parking Area
                  </label>
                  <select
                    id="car-pin-area"
                    value={pinLocationId === '__custom__' ? '__custom__' : resolvedPinLocationId}
                    onChange={(e) => {
                      const nextId = e.target.value;
                      setPinLocationId(nextId);
                      const found = parkingLocations.find((l) => l.id === nextId);
                      if (found) setPinAreaLabel(found.zone_name);
                      else if (nextId === '__custom__') setPinAreaLabel('');
                    }}
                    className="mt-1 min-h-[42px] w-full rounded-lg border border-[#D8DED9] bg-white px-3 text-xs font-medium text-[#18221D]"
                  >
                    {parkingLocations.map((lot) => (
                      <option key={lot.id} value={lot.id}>
                        {lot.zone_name} ({lot.bay_label})
                      </option>
                    ))}
                    <option value="__custom__">Other / Custom Parking Area</option>
                  </select>
                </div>

                {pinLocationId === '__custom__' || parkingLocations.length === 0 ? (
                  <div>
                    <label htmlFor="car-pin-custom-area" className="block font-semibold text-[#18221D]">
                      Custom Area Name
                    </label>
                    <input
                      id="car-pin-custom-area"
                      type="text"
                      value={pinAreaLabel}
                      onChange={(e) => setPinAreaLabel(e.target.value)}
                      placeholder="e.g. East Overflow Lot"
                      className="mt-1 min-h-[42px] w-full rounded-lg border border-[#D8DED9] bg-white px-3 text-xs text-[#18221D]"
                      required
                    />
                  </div>
                ) : null}

                <div className="grid grid-cols-3 gap-2">
                  <div>
                    <label htmlFor="car-pin-floor" className="block font-semibold text-[#18221D]">
                      Floor
                    </label>
                    <input
                      id="car-pin-floor"
                      type="text"
                      value={pinFloor}
                      onChange={(e) => setPinFloor(e.target.value)}
                      placeholder="e.g. Level 2"
                      className="mt-1 min-h-[42px] w-full rounded-lg border border-[#D8DED9] bg-white px-2.5 text-xs text-[#18221D]"
                    />
                  </div>
                  <div>
                    <label htmlFor="car-pin-zone" className="block font-semibold text-[#18221D]">
                      Zone / Row
                    </label>
                    <input
                      id="car-pin-zone"
                      type="text"
                      value={pinZone}
                      onChange={(e) => setPinZone(e.target.value)}
                      placeholder="e.g. Row B"
                      className="mt-1 min-h-[42px] w-full rounded-lg border border-[#D8DED9] bg-white px-2.5 text-xs text-[#18221D]"
                    />
                  </div>
                  <div>
                    <label htmlFor="car-pin-slot" className="block font-semibold text-[#18221D]">
                      Slot / Pillar
                    </label>
                    <input
                      id="car-pin-slot"
                      type="text"
                      value={pinSlot}
                      onChange={(e) => setPinSlot(e.target.value)}
                      placeholder="e.g. C-44"
                      className="mt-1 min-h-[42px] w-full rounded-lg border border-[#D8DED9] bg-white px-2.5 text-xs text-[#18221D]"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="car-pin-notes" className="block font-semibold text-[#18221D]">
                    Notes (Optional)
                  </label>
                  <input
                    id="car-pin-notes"
                    type="text"
                    value={pinNotes}
                    onChange={(e) => setPinNotes(e.target.value)}
                    placeholder="e.g. Near West Lift & shuttle sign"
                    className="mt-1 min-h-[42px] w-full rounded-lg border border-[#D8DED9] bg-white px-3 text-xs text-[#18221D]"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <button
                    type="button"
                    disabled={locatingGps}
                    onClick={handleCaptureGps}
                    className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg border border-[#D8DED9] bg-white px-3 py-1.5 font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-50"
                  >
                    <MapPin className="h-3.5 w-3.5 text-[#142D25]" aria-hidden="true" />
                    {locatingGps
                      ? 'Reading GPS...'
                      : pinCoords
                        ? `GPS Attached (${pinCoords.latitude}, ${pinCoords.longitude})`
                        : 'Save GPS Location (Optional)'}
                  </button>
                  {pinCoords ? (
                    <button
                      type="button"
                      onClick={() => setPinCoords(null)}
                      className="min-h-[36px] text-[11px] font-semibold text-[#7A2A18] hover:underline cursor-pointer"
                    >
                      Clear GPS
                    </button>
                  ) : null}
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    type="submit"
                    disabled={savingPin}
                    className="inline-flex min-h-[44px] flex-1 items-center justify-center rounded-lg bg-[#142D25] px-4 py-2 font-bold text-white hover:bg-[#1E4337] cursor-pointer disabled:opacity-50"
                  >
                    {savingPin ? 'Saving pin...' : savedPin ? 'Update Car Pin' : 'Save Car Pin'}
                  </button>
                  {savedPin ? (
                    <button
                      type="button"
                      onClick={() => setIsEditingPin(false)}
                      className="min-h-[44px] rounded-lg border border-[#D8DED9] bg-white px-3.5 py-2 font-semibold text-[#18221D] cursor-pointer"
                    >
                      Cancel
                    </button>
                  ) : null}
                </div>
              </form>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
