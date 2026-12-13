import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  DoorOpen,
  QrCode,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';

function formatLogTime(isoString) {
  if (!isoString) return '';
  try {
    return (
      new Intl.DateTimeFormat('en-IN', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        timeZone: 'Asia/Kolkata',
      }).format(new Date(isoString)) + ' IST'
    );
  } catch {
    return isoString;
  }
}

export default function GateValidationPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const { selectedVenue, setSelectedVenueId } = useVenue();

  const isStaffAuthorized =
    isAuthenticated && (user?.role === 'gate_staff' || user?.role === 'admin');
  const authorizedVenueId = user?.venue_id || selectedVenue?.id;

  const [selectedGateId, setSelectedGateId] = useState('');
  const [ticketRefInput, setTicketRefInput] = useState('');
  const [validating, setValidating] = useState(false);
  const [validationResult, setValidationResult] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loadingLogs, setLoadingLogs] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  useEffect(() => {
    if (user?.venue_id && selectedVenue?.id !== user.venue_id) {
      setSelectedVenueId(user.venue_id);
    }
  }, [user?.venue_id, selectedVenue?.id, setSelectedVenueId]);

  const venueGates = useMemo(
    () => selectedVenue?.accessPoints || [],
    [selectedVenue?.accessPoints]
  );

  const activeGateId = useMemo(() => {
    if (venueGates.some((g) => g.id === selectedGateId)) {
      return selectedGateId;
    }
    const firstOpen = venueGates.find((g) => !g.closed && !g.restricted);
    return firstOpen?.id || venueGates[0]?.id || '';
  }, [venueGates, selectedGateId]);

  const fetchLogs = useCallback(async () => {
    if (!isStaffAuthorized || !accessToken || !authorizedVenueId) return;
    setLoadingLogs(true);
    try {
      const rows = await apiClient.listTicketValidations(accessToken, authorizedVenueId);
      setLogs(rows);
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
      }
    } finally {
      setLoadingLogs(false);
    }
  }, [isStaffAuthorized, accessToken, authorizedVenueId, handleUnauthorized]);

  useEffect(() => {
    if (!isStaffAuthorized) return undefined;
    const timer = window.setTimeout(() => {
      fetchLogs();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [isStaffAuthorized, fetchLogs]);

  const handleValidateSubmit = async (e) => {
    e.preventDefault();
    if (!ticketRefInput.trim() || !activeGateId || validating) return;
    setValidating(true);
    setErrorMessage('');
    setValidationResult(null);
    try {
      const resp = await apiClient.validateTicket(accessToken, {
        venue_id: authorizedVenueId,
        gate_id: activeGateId,
        ticket_ref_or_token: ticketRefInput.trim(),
      });
      setValidationResult(resp);
      setTicketRefInput('');
      await fetchLogs();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Unable to validate pass right now.');
    } finally {
      setValidating(false);
    }
  };

  if (authStatus === 'checking' && !isAuthenticated) {
    return (
      <div className="mx-auto max-w-xl rounded-xl border border-[#E3E6E1] bg-white p-6 text-center text-sm text-[#46534D]">
        Checking your session...
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="mx-auto max-w-xl space-y-5">
        <PageHeader
          title="Gate Pass Validation"
          subtitle="Gate staff sign-in is required to scan and admit digital passes."
        />
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-6 text-center space-y-3">
          <ShieldAlert className="mx-auto h-8 w-8 text-[#142D25]" aria-hidden="true" />
          <h2 className="font-display text-lg font-bold text-[#18221D]">
            Staff Sign-In Required
          </h2>
          <p className="text-sm text-[#46534D]">
            Please sign in with an authorized gate staff or venue admin account.
          </p>
          <Link
            to="/login?redirect=/gate-validation"
            className="inline-flex min-h-[44px] items-center justify-center rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-semibold text-white"
          >
            Sign in as Staff
          </Link>
        </div>
      </div>
    );
  }

  if (!isStaffAuthorized) {
    return (
      <div className="mx-auto max-w-xl space-y-5">
        <PageHeader
          title="Gate Pass Validation"
          subtitle="Restricted to authorized gate staff and venue administrators."
        />
        <div
          role="alert"
          className="rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-6 text-sm text-[#7A2A18]"
        >
          Signed-in account role (<strong>{user.role}</strong>) does not have gate validation permission.
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Gate Pass Validation"
        subtitle={`Admit visitors at ${selectedVenue.name} using pass reference or scanned QR token.`}
        action={
          <button
            type="button"
            onClick={fetchLogs}
            disabled={loadingLogs}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-3.5 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer"
          >
            <RefreshCw className={`h-4 w-4 ${loadingLogs ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh log
          </button>
        }
      />

      <div className="flex flex-col gap-3 rounded-xl border border-[#E3E6E1] bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
        <VenueSelector compact />
        <span className="text-xs text-[#526059]">
          Gate staff and venue admins operate strictly within their assigned venue.
        </span>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleValidateSubmit}
          className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-6 lg:col-span-6"
        >
          <div className="flex items-center gap-2.5 border-b border-[#E3E6E1] pb-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
              <QrCode className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-[#18221D]">
                Manual Reference or QR Token Entry
              </h2>
              <p className="text-xs text-[#46534D]">
                Authorized for {selectedVenue.name}
              </p>
            </div>
          </div>

          <div>
            <label htmlFor="validation-gate" className="block text-xs font-semibold text-[#18221D]">
              Entrance Gate
            </label>
            <select
              id="validation-gate"
              value={activeGateId}
              onChange={(e) => setSelectedGateId(e.target.value)}
              className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3 text-sm font-medium text-[#18221D]"
            >
              {venueGates.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name} ({g.status})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="ticket-ref-input" className="block text-xs font-semibold text-[#18221D]">
              Ticket Reference (e.g. A360-KVA-108-22) or QR Token
            </label>
            <input
              id="ticket-ref-input"
              type="text"
              value={ticketRefInput}
              onChange={(e) => setTicketRefInput(e.target.value)}
              placeholder="Paste QR token or type pass reference..."
              className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3.5 font-mono text-sm text-[#18221D] focus:border-[#142D25] focus:bg-white focus:outline-none"
              required
            />
          </div>

          <button
            type="submit"
            disabled={validating || !ticketRefInput.trim() || !activeGateId}
            className="inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#1C3D32] cursor-pointer disabled:opacity-60"
          >
            <DoorOpen className="h-4 w-4 text-[#B9F34D]" aria-hidden="true" />
            {validating ? 'Validating...' : 'Validate Pass'}
          </button>

          {errorMessage ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] p-3 text-xs text-[#7A2A18]"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{errorMessage}</span>
            </div>
          ) : null}

          {validationResult ? (
            <div
              role="status"
              className={`rounded-xl border p-4 ${
                validationResult.valid
                  ? 'border-[#C9DEC3] bg-[#F1FCE0] text-[#142D25]'
                  : 'border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]'
              }`}
            >
              <div className="flex items-start gap-2.5">
                {validationResult.valid ? (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                ) : (
                  <XCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                )}
                <div>
                  <p className="font-display text-base font-bold">
                    {validationResult.message}
                  </p>
                  <p className="mt-1 text-xs">
                    Outcome: <strong>{validationResult.outcome.replace('_', ' ')}</strong>
                    {validationResult.pass_code ? ` · Pass ${validationResult.pass_code}` : ''}
                    {validationResult.holder_label ? ` · ${validationResult.holder_label}` : ''}
                  </p>
                </div>
              </div>
            </div>
          ) : null}
        </form>

        <section className="space-y-3 rounded-xl border border-[#E3E6E1] bg-white p-6 lg:col-span-6">
          <h2 className="font-display text-base font-bold text-[#18221D]">
            Recent Validation Attempts ({logs.length})
          </h2>
          {logs.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[#D8DED9] bg-[#FAFAF7] p-6 text-center text-xs text-[#526059]">
              No validation attempts recorded for this venue yet.
            </div>
          ) : (
            <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
              {logs.map((entry) => (
                <div
                  key={entry.id}
                  className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-[#142D25]">
                      {entry.submitted_reference}
                    </span>
                    <span
                      className={`rounded px-2 py-0.5 font-semibold ${
                        entry.outcome === 'valid'
                          ? 'bg-[#F1FCE0] text-[#142D25] border border-[#C9DEC3]'
                          : 'bg-[#FDF3F0] text-[#7A2A18] border border-[#E8C5BA]'
                      }`}
                    >
                      {entry.outcome.replace('_', ' ')}
                    </span>
                  </div>
                  <p className="mt-1 text-[#18221D]">{entry.message}</p>
                  <p className="mt-0.5 text-[11px] text-[#526059]">
                    Gate: {entry.gate_id} · {formatLogTime(entry.validated_at)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
