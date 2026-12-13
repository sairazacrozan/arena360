
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Compass,
  Info,
  KeyRound,
  RefreshCw,
  ShieldCheck,
  Ticket,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import SmartImage from '../components/SmartImage';
import TicketCard from '../components/TicketCard';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';

export default function MyTicketsPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const { selectedVenue, venues } = useVenue();

  const [tickets, setTickets] = useState([]);
  const [qrByTicket, setQrByTicket] = useState({});
  const [recommendation, setRecommendation] = useState(null);
  const [filterSelection, setFilterSelection] = useState({
    venueId: selectedVenue.id,
    filter: 'current',
  });
  const [loading, setLoading] = useState(false);
  const [issuingPass, setIssuingPass] = useState(false);
  const [passNotice, setPassNotice] = useState('');
  const [errorMessage, setErrorMessage] = useState('');

  const venueId = selectedVenue.id;
  const userRole = user?.role || null;
  const venueFilter =
    filterSelection.venueId === venueId
      ? filterSelection.filter
      : 'current';

  const setVenueFilter = (filter) => {
    setFilterSelection({
      venueId,
      filter,
    });
  };
  if (filterSelection.venueId !== venueId) {
    setFilterSelection({
      venueId,
      filter: 'current',
    });
    setRecommendation(null);
    setPassNotice('');
  }



  const loadPasses = useCallback(async () => {
    if (!isAuthenticated || !accessToken || !venueId) return;
    setLoading(true);
    setErrorMessage('');
    try {
      const list = await apiClient.listTickets(
        accessToken,
        userRole === 'visitor' ? null : venueId
      );
      setTickets(list);

      if (list.length > 0) {
        const qrEntries = await Promise.all(
          list.map(async (t) => {
            try {
              const qr = await apiClient.getTicketQr(accessToken, t.id);
              return [t.id, qr];
            } catch {
              return [t.id, null];
            }
          })
        );
        setQrByTicket(Object.fromEntries(qrEntries));
      } else {
        setQrByTicket({});
      }

      const venuePass =
        list.find(
          (t) => t.venue_id === venueId && t.is_currently_valid === true
        ) || null;
      if (userRole === 'visitor' && venuePass) {
        try {
          const rec = await apiClient.getGateRecommendation(
            venueId,
            { ticket_id: venuePass.id, reserve_allocation: false },
            accessToken
          );
          setRecommendation(rec);
        } catch {
          setRecommendation(null);
        }
      } else {
        setRecommendation(null);
      }
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Unable to load your passes right now.');
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, accessToken, venueId, userRole, handleUnauthorized]);

  useEffect(() => {
    if (!isAuthenticated) return undefined;
    const timer = window.setTimeout(() => {
      loadPasses();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [isAuthenticated, loadPasses]);

  const handleGetDemoPass = async () => {
    if (!isAuthenticated || !accessToken || userRole !== 'visitor' || issuingPass) return;
    setIssuingPass(true);
    setErrorMessage('');
    setPassNotice('');
    try {
      const issued = await apiClient.issueDemoPass(accessToken, venueId, false);
      setPassNotice(
        `Demo venue pass (${issued.pass_code}) added for ${selectedVenue.name}.`
      );
      setVenueFilter('current');
      await loadPasses();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Unable to issue a demonstration venue pass right now.');
    } finally {
      setIssuingPass(false);
    }
  };

  const hasPassForSelectedVenue = useMemo(
    () => tickets.some((t) => t.venue_id === venueId && t.is_currently_valid !== false),
    [tickets, venueId]
  );

  const filteredTickets = useMemo(() => {
    if (venueFilter === 'all') return tickets;
    if (venueFilter === 'current') return tickets.filter((t) => t.venue_id === venueId);
    return tickets.filter((t) => t.venue_id === venueFilter);
  }, [tickets, venueFilter, venueId]);

  const passVenueCounts = useMemo(() => {
    const map = new Map();
    for (const t of tickets) {
      map.set(t.venue_id, (map.get(t.venue_id) || 0) + 1);
    }
    return map;
  }, [tickets]);

  return (
    <div className="space-y-6">
      <PageHeader
        title={selectedVenue.terminology.passesTitle}
        subtitle={
          isAuthenticated
            ? `Digital entry passes for ${user?.display_name} at ${selectedVenue.name}.`
            : `Sign in to view your scannable digital passes at ${selectedVenue.name}.`
        }
        action={
          <div className="flex flex-wrap items-center gap-2">
            {isAuthenticated ? (
              <button
                type="button"
                onClick={loadPasses}
                disabled={loading}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-3.5 py-2 text-xs font-medium text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer"
              >
                <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
                Refresh
              </button>
            ) : null}
            <Link
              to="/gates"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-3.5 py-2 text-xs font-medium text-[#18221D] hover:bg-[#F2F4F0]"
            >
              <Compass className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
              Find quickest entrance
            </Link>
          </div>
        }
      />

      <VenueSelector compact />

      {/* Venue Banner */}
      <div className="relative overflow-hidden rounded-xl border border-[#E3E6E1] bg-[#142D25]">
        <SmartImage
          src={selectedVenue.heroImage}
          alt={selectedVenue.heroAlt}
          className="h-32 w-full object-cover opacity-50 sm:h-36"
        />
        <div className="absolute inset-0 flex flex-col justify-end bg-gradient-to-t from-[#142D25]/95 to-transparent p-4 text-white">
          <p className="text-xs font-semibold text-[#B9F34D]">{selectedVenue.typeLabel}</p>
          <p className="font-display text-lg font-bold">
            {selectedVenue.name} · {selectedVenue.city}
          </p>
        </div>
      </div>

      {authStatus === 'checking' && !isAuthenticated ? (
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#46534D]">
          Checking your session and loading passes...
        </div>
      ) : !isAuthenticated ? (
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center space-y-3">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-[#F1FCE0] text-[#142D25]">
            <KeyRound className="h-6 w-6" aria-hidden="true" />
          </div>
          <h2 className="font-display text-lg font-bold text-[#18221D]">
            Sign in to access your digital passes
          </h2>
          <p className="mx-auto max-w-md text-sm text-[#46534D]">
            Passes and scannable QR tokens are protected per visitor account. Sign in or create a free visitor pass to get started.
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link
              to="/login?redirect=/tickets"
              className="inline-flex min-h-[44px] items-center rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-semibold text-white"
            >
              Sign In
            </Link>
            <Link
              to="/register?redirect=/tickets"
              className="inline-flex min-h-[44px] items-center rounded-lg bg-[#B9F34D] px-5 py-2.5 text-sm font-bold text-[#142D25]"
            >
              Create Account
            </Link>
          </div>
        </div>
      ) : (
        <>
          {errorMessage ? (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-4 text-xs text-[#7A2A18]"
            >
              <span className="inline-flex items-center gap-2 font-medium">
                <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                {errorMessage}
              </span>
              <button
                type="button"
                onClick={loadPasses}
                className="min-h-[36px] rounded bg-[#7A2A18] px-3 py-1 font-semibold text-white cursor-pointer"
              >
                Retry
              </button>
            </div>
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
              <Link to="/shuttle-parking" className="font-bold underline">
                Go to Shuttle &amp; Parking
              </Link>
            </div>
          ) : null}

          {userRole === 'visitor' && !loading && !hasPassForSelectedVenue ? (
            <div className="flex flex-col gap-3 rounded-xl border border-[#E6D5A7] bg-[#FDF9EC] p-4 text-xs text-[#5C4612] sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-1">
                <p className="font-display text-sm font-bold text-[#18221D]">
                  Plan your visit to {selectedVenue.name}
                </p>
                <p className="leading-relaxed">
                  You don&apos;t have a pass for {selectedVenue.name} yet. Obtain a demonstration venue pass (not a real purchased ticket) to unlock shuttle reservations, GateFlow pass routing, and SeatServe ordering here.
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
            </div>
          ) : null}

          {userRole === 'visitor' ? (
            <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter passes by venue">
              <button
                type="button"
                onClick={() => setVenueFilter('all')}
                className={`min-h-[38px] rounded-lg border px-3 py-1.5 text-xs font-semibold cursor-pointer ${venueFilter === 'all'
                  ? 'border-[#142D25] bg-[#142D25] text-white'
                  : 'border-[#E3E6E1] bg-white text-[#18221D] hover:bg-[#F2F4F0]'
                  }`}
              >
                All Venues ({tickets.length})
              </button>
              <button
                type="button"
                onClick={() => setVenueFilter('current')}
                className={`min-h-[38px] rounded-lg border px-3 py-1.5 text-xs font-semibold cursor-pointer ${venueFilter === 'current'
                  ? 'border-[#142D25] bg-[#142D25] text-white'
                  : 'border-[#E3E6E1] bg-white text-[#18221D] hover:bg-[#F2F4F0]'
                  }`}
              >
                {selectedVenue.name} ({passVenueCounts.get(venueId) || 0})
              </button>
              {venues
                .filter((v) => v.id !== venueId)
                .map((v) => (
                  <button
                    key={v.id}
                    type="button"
                    onClick={() => setVenueFilter(v.id)}
                    className={`min-h-[38px] rounded-lg border px-3 py-1.5 text-xs font-semibold cursor-pointer ${venueFilter === v.id
                      ? 'border-[#142D25] bg-[#142D25] text-white'
                      : 'border-[#E3E6E1] bg-white text-[#18221D] hover:bg-[#F2F4F0]'
                      }`}
                  >
                    {v.name} ({passVenueCounts.get(v.id) || 0})
                  </button>
                ))}
            </div>
          ) : null}

          {recommendation?.has_recommendation && recommendation.recommended_gate ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#C9DEC3] bg-[#F1FCE0] p-4 text-xs text-[#142D25]">
              <div className="flex items-start gap-2.5">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-display text-sm font-bold">
                    {recommendation.headline}
                  </p>
                  <p className="mt-0.5">{recommendation.explanation}</p>
                </div>
              </div>
              <Link
                to="/gates"
                className="min-h-[36px] rounded-lg bg-[#142D25] px-3.5 py-2 font-semibold text-white"
              >
                Open GateFlow
              </Link>
            </div>
          ) : null}

          {loading && tickets.length === 0 ? (
            <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#46534D]">
              Loading your digital passes...
            </div>
          ) : filteredTickets.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#CBD2CC] bg-white p-8 text-center space-y-3">
              <p className="font-display text-base font-bold text-[#18221D]">
                No passes found for {venueFilter === 'current' ? selectedVenue.name : 'this filter'}
              </p>
              <p className="text-sm text-[#46534D]">
                {userRole === 'visitor'
                  ? `You can switch filters above or get a free demonstration pass for ${selectedVenue.name}.`
                  : `Staff ticket access is scoped to ${user?.venue_id}.`}
              </p>
              {userRole === 'visitor' && !hasPassForSelectedVenue ? (
                <button
                  type="button"
                  onClick={handleGetDemoPass}
                  disabled={issuingPass}
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-bold text-white cursor-pointer disabled:opacity-60"
                >
                  <Ticket className="h-4 w-4 text-[#B9F34D]" aria-hidden="true" />
                  {issuingPass ? 'Issuing demo pass...' : 'Get a venue pass'}
                </button>
              ) : null}
            </div>
          ) : (
            <div className="space-y-4">
              {filteredTickets.map((pass) => (
                <TicketCard
                  key={pass.id}
                  pass={pass}
                  qrData={qrByTicket[pass.id] || null}
                />
              ))}
            </div>
          )}

          <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-xs text-[#526059]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
            <p>
              QR codes contain only an opaque cryptographically random ticket token — never your email, password, or session credentials.
            </p>
          </div>
        </>
      )}
    </div>
  );
}
