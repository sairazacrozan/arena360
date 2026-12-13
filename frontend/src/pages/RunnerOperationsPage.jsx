import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Bike,
  CheckCircle2,
  Clock,
  MapPin,
  PackageCheck,
  RefreshCw,
  Store,
  UserCheck,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useRealtime, useRealtimeEvents } from '../hooks/useRealtime';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';
import { formatCurrency } from '../utils/formatters';

function getRunnerStatusStyle(status) {
  if (status === 'available') {
    return 'border border-[#C9DEC3] bg-[#F1FCE0] text-[#142D25]';
  }
  if (status === 'delivering') {
    return 'border border-[#8FB7D9] bg-[#EEF6FC] text-[#194266]';
  }
  return 'border border-[#E3E6E1] bg-[#FAFAF7] text-[#526059]';
}

function getDeliveryBadgeStyle(status) {
  if (status === 'ready_for_pickup') {
    return 'bg-[#142D25] text-[#B9F34D]';
  }
  if (status === 'en_route') {
    return 'border border-[#8FB7D9] bg-[#EEF6FC] text-[#194266]';
  }
  return 'border border-[#C9DEC3] bg-[#F4F8F2] text-[#2B4E3C]';
}

function DeliveryCard({ delivery, onUpdateStatus, busyDeliveryId }) {
  const isBusy = busyDeliveryId === delivery.id;

  return (
    <article className="rounded-xl border border-[#E3E6E1] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-display text-base font-bold text-[#18221D]">
              Order {delivery.order_reference}
            </h3>
            <span
              className={`rounded-md px-2.5 py-0.5 text-xs font-semibold ${getDeliveryBadgeStyle(
                delivery.status
              )}`}
            >
              {delivery.status_label}
            </span>
          </div>
          <p className="mt-1 text-sm text-[#46534D]">
            {delivery.items_summary} · {formatCurrency(delivery.total_inr)}
          </p>
        </div>

        <span className="inline-flex items-center gap-1 rounded-md border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-1 text-xs font-medium text-[#46534D]">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
          Est. walk {delivery.estimated_walk_mins} mins
        </span>
      </div>

      <div className="mt-4 grid gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 sm:grid-cols-2">
        <div className="flex items-start gap-2.5">
          <Store
            className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#526059]">
              Pickup Kitchen
            </p>
            <p className="mt-0.5 text-sm font-medium text-[#18221D]">
              {delivery.pickup_vendor_name}
            </p>
            <p className="text-xs text-[#526059]">{delivery.pickup_area}</p>
          </div>
        </div>

        <div className="flex items-start gap-2.5">
          <MapPin
            className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#526059]">
              Customer Delivery Spot
            </p>
            <p className="mt-0.5 text-sm font-medium text-[#18221D]">
              {delivery.dropoff_label}
            </p>
            <p className="text-xs capitalize text-[#526059]">
              {delivery.dropoff_type}
            </p>
          </div>
        </div>
      </div>

      {delivery.status !== 'delivered' ? (
        <div className="mt-4 flex flex-wrap items-center gap-2.5">
          {delivery.status === 'ready_for_pickup' ? (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onUpdateStatus(delivery.id, 'en_route')}
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#1E4337] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] disabled:cursor-not-allowed disabled:opacity-60"
            >
              <PackageCheck className="h-4 w-4" aria-hidden="true" />
              {isBusy ? 'Confirming...' : 'Confirm Pickup'}
            </button>
          ) : null}

          {delivery.status === 'en_route' ? (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onUpdateStatus(delivery.id, 'delivered')}
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#B9F34D] px-4 py-2 text-sm font-semibold text-[#142D25] transition hover:bg-[#A8E53B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] disabled:cursor-not-allowed disabled:opacity-60"
            >
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              {isBusy ? 'Completing...' : 'Mark Delivered'}
            </button>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}

export default function RunnerOperationsPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const { selectedVenue, isLoadingVenue, setSelectedVenueId } = useVenue();
  const runners = useMemo(() => selectedVenue?.runners || [], [selectedVenue]);

  const isRunnerAuthorized =
    isAuthenticated && (user?.role === 'runner' || user?.role === 'admin');

  useEffect(() => {
    if (user?.venue_id && selectedVenue?.id !== user.venue_id) {
      setSelectedVenueId(user.venue_id);
    }
  }, [user?.venue_id, selectedVenue?.id, setSelectedVenueId]);

  const [selectedRunnerId, setSelectedRunnerId] = useState('');
  const [deliveriesData, setDeliveriesData] = useState(null);
  const [isLoadingDeliveries, setIsLoadingDeliveries] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [actionError, setActionError] = useState('');
  const [busyDeliveryId, setBusyDeliveryId] = useState('');

  const activeRunnerId = useMemo(() => {
    if (user?.role === 'runner' && user?.runner_id) {
      return user.runner_id;
    }
    if (runners.some((r) => r.id === selectedRunnerId)) {
      return selectedRunnerId;
    }
    return runners[0]?.id || '';
  }, [user?.role, user?.runner_id, runners, selectedRunnerId]);

  const fallbackRunner = useMemo(
    () => runners.find((r) => r.id === activeRunnerId) || null,
    [runners, activeRunnerId]
  );

  const loadDeliveries = useCallback(
    async ({ silent = false } = {}) => {
      if (!isRunnerAuthorized || !accessToken || !activeRunnerId) return;
      if (!silent) {
        setIsLoadingDeliveries(true);
      }
      setErrorMessage('');
      try {
        const response = await apiClient.listRunnerDeliveries(activeRunnerId, accessToken);
        setDeliveriesData(response);
      } catch (err) {
        if (err?.status === 401) {
          handleUnauthorized();
          return;
        }
        setErrorMessage(
          err?.message || 'Unable to load assigned deliveries right now.'
        );
      } finally {
        if (!silent) {
          setIsLoadingDeliveries(false);
        }
      }
    },
    [isRunnerAuthorized, accessToken, activeRunnerId, handleUnauthorized]
  );

  const { isLive } = useRealtime();

  useEffect(() => {
    if (!isRunnerAuthorized) return undefined;
    const timer = window.setTimeout(() => {
      loadDeliveries();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [isRunnerAuthorized, loadDeliveries]);

  useRealtimeEvents(['order.status_changed'], () => {
    if (isRunnerAuthorized) {
      loadDeliveries({ silent: true });
    }
  });

  useEffect(() => {
    if (!isRunnerAuthorized || isLive) return undefined;
    const pollTimer = window.setInterval(() => {
      loadDeliveries({ silent: true });
    }, 10000);
    return () => window.clearInterval(pollTimer);
  }, [isRunnerAuthorized, isLive, loadDeliveries]);

  const handleUpdateDeliveryStatus = async (deliveryId, nextStatus) => {
    if (!accessToken || !activeRunnerId || busyDeliveryId) return;
    setBusyDeliveryId(deliveryId);
    setActionError('');
    try {
      await apiClient.updateDeliveryStatus(deliveryId, nextStatus, accessToken);
      await loadDeliveries();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Failed to update delivery status.');
    } finally {
      setBusyDeliveryId('');
    }
  };

  const runnerInfo = deliveriesData?.runner || fallbackRunner;
  const activeDeliveries = deliveriesData?.active_deliveries || [];
  const completedDeliveries = deliveriesData?.completed_deliveries || [];

  if (authStatus === 'checking' && !isAuthenticated) {
    return (
      <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#46534D]">
        Checking your runner session...
      </div>
    );
  }

  if (!isRunnerAuthorized) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Runner Dispatch Queue"
          subtitle="Authenticated delivery runner or venue administrator sign-in is required."
        />
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center space-y-3">
          <h2 className="font-display text-lg font-bold text-[#18221D]">
            {isAuthenticated
              ? `Role '${user?.role}' cannot access runner dispatches`
              : 'Runner Sign-In Required'}
          </h2>
          <p className="text-sm text-[#46534D]">
            Sign in with a delivery runner or administrator account to manage pickups and drop-offs.
          </p>
          <Link
            to="/login?redirect=/runner"
            className="inline-flex min-h-[44px] items-center rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-semibold text-white"
          >
            Sign In
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Runner Dispatch Queue"
        subtitle="Collect prepared SeatServe orders from kitchens and complete handoffs to visitor locations."
        action={
          <button
            type="button"
            disabled={isLoadingDeliveries || !activeRunnerId}
            onClick={loadDeliveries}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#D5DDD6] bg-white px-3.5 py-2 text-sm font-semibold text-[#18221D] transition hover:bg-[#FAFAF7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] cursor-pointer disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${isLoadingDeliveries ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            Refresh
          </button>
        }
      />

      <div className="flex flex-col gap-4 rounded-xl border border-[#E3E6E1] bg-white p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
            <Bike className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <label
              htmlFor="runner-actor-select"
              className="block text-xs font-semibold uppercase tracking-wide text-[#526059]"
            >
              Active Runner ({user?.role === 'admin' ? 'Admin View' : 'Authenticated'})
            </label>
            <select
              id="runner-actor-select"
              value={activeRunnerId}
              disabled={isLoadingVenue || runners.length === 0 || user?.role === 'runner'}
              onChange={(e) => setSelectedRunnerId(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-lg border border-[#D5DDD6] bg-[#FAFAF7] px-3 py-1.5 text-sm font-semibold text-[#18221D] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] sm:w-auto"
            >
              {runners.map((runner) => (
                <option key={runner.id} value={runner.id}>
                  {runner.displayName}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <VenueSelector compact />
          {runnerInfo ? (
            <span
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold capitalize ${getRunnerStatusStyle(
                runnerInfo.status
              )}`}
            >
              <UserCheck className="h-4 w-4" aria-hidden="true" />
              Availability: {runnerInfo.status}
            </span>
          ) : null}
        </div>
      </div>

      {actionError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-4 text-sm text-[#7A2A18]"
        >
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
            <span>{actionError}</span>
          </div>
          <button
            type="button"
            onClick={() => setActionError('')}
            className="min-h-[44px] rounded-lg border border-[#E8C5BA] bg-white px-3 py-1.5 text-xs font-semibold text-[#7A2A18]"
          >
            Dismiss
          </button>
        </div>
      ) : null}

      {errorMessage ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-5 text-sm text-[#7A2A18]"
        >
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
          <button
            type="button"
            onClick={loadDeliveries}
            className="min-h-[44px] rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white"
          >
            Retry
          </button>
        </div>
      ) : null}

      {isLoadingDeliveries && !deliveriesData ? (
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#526059]">
          Loading dispatch queue...
        </div>
      ) : null}

      {!isLoadingDeliveries || deliveriesData ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="space-y-4" aria-labelledby="active-deliveries-heading">
            <div className="flex items-center justify-between">
              <h2
                id="active-deliveries-heading"
                className="font-display text-lg font-bold text-[#18221D]"
              >
                Active Deliveries ({activeDeliveries.length})
              </h2>
              <span className="text-xs font-medium text-[#526059]">
                Pickup & drop-off
              </span>
            </div>

            {activeDeliveries.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#D5DDD6] bg-white p-6 text-center text-sm text-[#526059]">
                No active deliveries assigned to this runner right now.
              </div>
            ) : (
              <div className="space-y-4">
                {activeDeliveries.map((delivery) => (
                  <DeliveryCard
                    key={delivery.id}
                    delivery={delivery}
                    onUpdateStatus={handleUpdateDeliveryStatus}
                    busyDeliveryId={busyDeliveryId}
                  />
                ))}
              </div>
            )}
          </section>

          <section
            className="space-y-4"
            aria-labelledby="completed-deliveries-heading"
          >
            <div className="flex items-center justify-between">
              <h2
                id="completed-deliveries-heading"
                className="font-display text-lg font-bold text-[#18221D]"
              >
                Completed Deliveries ({completedDeliveries.length})
              </h2>
              <span className="text-xs font-medium text-[#526059]">
                Handed off today
              </span>
            </div>

            {completedDeliveries.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#D5DDD6] bg-white p-6 text-center text-sm text-[#526059]">
                No completed deliveries recorded yet.
              </div>
            ) : (
              <div className="space-y-4">
                {completedDeliveries.map((delivery) => (
                  <DeliveryCard
                    key={delivery.id}
                    delivery={delivery}
                    onUpdateStatus={handleUpdateDeliveryStatus}
                    busyDeliveryId={busyDeliveryId}
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      ) : null}
    </div>
  );
}
