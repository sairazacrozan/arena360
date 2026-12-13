import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Bike,
  CalendarClock,
  CheckCircle2,
  ChefHat,
  Clock,
  MapPin,
  PackageCheck,
  RefreshCw,
  Store,
  Utensils,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useRealtime, useRealtimeEvents } from '../hooks/useRealtime';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';
import { formatCurrency } from '../utils/formatters';

const STATUS_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'pending', label: 'Pending' },
  { id: 'accepted', label: 'Accepted' },
  { id: 'preparing', label: 'Preparing' },
  { id: 'ready', label: 'Ready' },
  { id: 'on_the_way', label: 'Out for delivery' },
  { id: 'delivered', label: 'Delivered' },
  { id: 'cancelled', label: 'Cancelled' },
];

function getStatusBadgeClass(status) {
  switch (status) {
    case 'pending':
      return 'border border-[#D5B263] bg-[#FFF8E6] text-[#6B4E08]';
    case 'accepted':
      return 'border border-[#C9DEC3] bg-[#F1FCE0] text-[#142D25]';
    case 'preparing':
      return 'border border-[#9BD360] bg-[#E8F8CE] text-[#142D25]';
    case 'ready':
      return 'bg-[#142D25] text-[#B9F34D]';
    case 'on_the_way':
      return 'border border-[#8FB7D9] bg-[#EEF6FC] text-[#194266]';
    case 'delivered':
      return 'border border-[#C9DEC3] bg-[#F4F8F2] text-[#2B4E3C]';
    case 'cancelled':
      return 'border border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]';
    default:
      return 'border border-[#E3E6E1] bg-[#FAFAF7] text-[#46534D]';
  }
}

function VendorOrderCard({
  order,
  runners,
  selectedRunnerByOrder,
  onSelectRunner,
  onUpdateStatus,
  onAssignRunner,
  busyOrderId,
}) {
  const isBusy = busyOrderId === order.id;
  const chosenRunnerId =
    selectedRunnerByOrder[order.id] ?? runners[0]?.id ?? '';

  return (
    <article className="rounded-xl border border-[#E3E6E1] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-display text-base font-bold text-[#18221D]">
              Order {order.order_reference}
            </h3>
            <span
              className={`rounded-md px-2.5 py-0.5 text-xs font-semibold ${getStatusBadgeClass(
                order.status
              )}`}
            >
              {order.status_label}
            </span>
            {order.delivery_mode === 'scheduled' && order.due_for_prep ? (
              <span className="inline-flex items-center gap-1 rounded-md border border-[#D5B263] bg-[#FFF8E6] px-2 py-0.5 text-xs font-semibold text-[#6B4E08]">
                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                Due for prep
              </span>
            ) : null}
          </div>
          <p className="mt-1 text-sm text-[#46534D]">
            {order.scheduled_for_label} · Total {formatCurrency(order.total_inr)}
          </p>
        </div>

        <span className="rounded-md border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-1 text-xs font-medium text-[#46534D]">
          Demo order
        </span>
      </div>

      <div className="mt-4 grid gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 sm:grid-cols-2">
        <div className="flex items-start gap-2.5">
          <MapPin
            className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#526059]">
              Delivery Location
            </p>
            <p className="mt-0.5 text-sm font-medium text-[#18221D]">
              {order.delivery_location_label}
            </p>
            <p className="text-xs capitalize text-[#526059]">
              {order.delivery_location_type}
            </p>
          </div>
        </div>

        <div className="flex items-start gap-2.5">
          <Utensils
            className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-[#526059]">
              Items
            </p>
            <ul className="mt-0.5 space-y-0.5 text-sm text-[#18221D]">
              {order.items.map((item) => (
                <li key={item.menu_item_id}>
                  {item.quantity}× {item.name}{' '}
                  <span className="text-xs text-[#526059]">
                    ({formatCurrency(item.line_total_inr)})
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      {order.customer_note ? (
        <p className="mt-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3 py-2 text-xs text-[#46534D]">
          <strong className="font-semibold text-[#18221D]">Visitor note:</strong>{' '}
          {order.customer_note}
        </p>
      ) : null}

      {order.delivery ? (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#C9DEC3] bg-[#F4F8F2] px-3.5 py-2.5 text-xs text-[#142D25]">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <Bike className="h-4 w-4" aria-hidden="true" />
            Runner: {order.delivery.runner_name || order.delivery.runner_id} (
            {order.delivery.status.replace('_', ' ')})
          </span>
          <span>Est. walk {order.delivery.estimated_walk_mins} mins</span>
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-2.5">
        {order.status === 'pending' ? (
          <button
            type="button"
            disabled={isBusy}
            onClick={() => onUpdateStatus(order.id, 'accepted')}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#1E4337] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {isBusy ? 'Updating...' : 'Accept Order'}
          </button>
        ) : null}

        {order.status === 'accepted' ? (
          <button
            type="button"
            disabled={isBusy}
            onClick={() => onUpdateStatus(order.id, 'preparing')}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#1E4337] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <ChefHat className="h-4 w-4" aria-hidden="true" />
            {isBusy ? 'Updating...' : 'Start Preparation'}
          </button>
        ) : null}

        {order.status === 'preparing' ? (
          <button
            type="button"
            disabled={isBusy}
            onClick={() => onUpdateStatus(order.id, 'ready')}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#B9F34D] px-4 py-2 text-sm font-semibold text-[#142D25] transition hover:bg-[#A8E53B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <PackageCheck className="h-4 w-4" aria-hidden="true" />
            {isBusy ? 'Updating...' : 'Mark Ready for Pickup'}
          </button>
        ) : null}

        {order.status === 'ready' && !order.delivery ? (
          <div className="flex flex-wrap items-center gap-2">
            {runners.length > 0 ? (
              <>
                <label className="sr-only" htmlFor={`runner-select-${order.id}`}>
                  Select delivery runner for order {order.order_reference}
                </label>
                <select
                  id={`runner-select-${order.id}`}
                  value={chosenRunnerId}
                  disabled={isBusy}
                  onChange={(e) => onSelectRunner(order.id, e.target.value)}
                  className="min-h-[44px] rounded-lg border border-[#D5DDD6] bg-white px-3 py-2 text-sm text-[#18221D] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25]"
                >
                  {runners.map((runner) => (
                    <option
                      key={runner.id}
                      value={runner.id}
                      disabled={runner.status === 'offline'}
                    >
                      {runner.displayName} ({runner.status})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={isBusy || !chosenRunnerId}
                  onClick={() => onAssignRunner(order.id, chosenRunnerId)}
                  className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#1E4337] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <Bike className="h-4 w-4" aria-hidden="true" />
                  {isBusy ? 'Assigning...' : 'Assign Runner'}
                </button>
              </>
            ) : (
              <span className="text-xs font-medium text-[#7A2A18]">
                No delivery runners registered for this venue.
              </span>
            )}
          </div>
        ) : null}
      </div>
    </article>
  );
}

export default function VendorOperationsPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const { selectedVenue, isLoadingVenue, setSelectedVenueId } = useVenue();
  const vendors = useMemo(() => selectedVenue?.vendors || [], [selectedVenue]);
  const runners = useMemo(() => selectedVenue?.runners || [], [selectedVenue]);

  const isVendorAuthorized =
    isAuthenticated && (user?.role === 'vendor' || user?.role === 'admin');

  useEffect(() => {
    if (user?.venue_id && selectedVenue?.id !== user.venue_id) {
      setSelectedVenueId(user.venue_id);
    }
  }, [user?.venue_id, selectedVenue?.id, setSelectedVenueId]);

  const [selectedVendorId, setSelectedVendorId] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [ordersData, setOrdersData] = useState(null);
  const [isLoadingOrders, setIsLoadingOrders] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [actionError, setActionError] = useState('');
  const [busyOrderId, setBusyOrderId] = useState('');
  const [selectedRunnerByOrder, setSelectedRunnerByOrder] = useState({});
  const [vendorMenuItems, setVendorMenuItems] = useState([]);
  const [busyMenuItemId, setBusyMenuItemId] = useState('');

  const activeVendorId = useMemo(() => {
    if (user?.role === 'vendor' && user?.vendor_id) {
      return user.vendor_id;
    }
    if (vendors.some((v) => v.id === selectedVendorId)) {
      return selectedVendorId;
    }
    return vendors[0]?.id || '';
  }, [user?.role, user?.vendor_id, vendors, selectedVendorId]);

  const activeVendor = useMemo(
    () => vendors.find((v) => v.id === activeVendorId) || null,
    [vendors, activeVendorId]
  );

  const loadVendorOrders = useCallback(
    async ({ silent = false } = {}) => {
      if (!isVendorAuthorized || !accessToken || !activeVendorId) return;
      if (!silent) {
        setIsLoadingOrders(true);
      }
      setErrorMessage('');
      try {
        const [response, menuResp] = await Promise.all([
          apiClient.listVendorOrders(activeVendorId, statusFilter, accessToken),
          apiClient.getVendorMenuManage(activeVendorId, accessToken),
        ]);
        setOrdersData(response);
        setVendorMenuItems(menuResp?.items || []);
      } catch (err) {
        if (err?.status === 401) {
          handleUnauthorized();
          return;
        }
        setErrorMessage(
          err?.message || 'Unable to load kitchen orders right now.'
        );
      } finally {
        if (!silent) {
          setIsLoadingOrders(false);
        }
      }
    },
    [isVendorAuthorized, accessToken, activeVendorId, statusFilter, handleUnauthorized]
  );

  const { isLive } = useRealtime();

  useEffect(() => {
    if (!isVendorAuthorized) return undefined;
    const timer = window.setTimeout(() => {
      loadVendorOrders();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [isVendorAuthorized, loadVendorOrders]);

  useRealtimeEvents(['order.created', 'order.status_changed'], () => {
    if (isVendorAuthorized) {
      loadVendorOrders({ silent: true });
    }
  });

  useEffect(() => {
    if (!isVendorAuthorized || isLive) return undefined;
    const pollTimer = window.setInterval(() => {
      loadVendorOrders({ silent: true });
    }, 10000);
    return () => window.clearInterval(pollTimer);
  }, [isVendorAuthorized, isLive, loadVendorOrders]);

  const handleUpdateStatus = async (orderId, nextStatus) => {
    if (!accessToken || !activeVendorId || busyOrderId) return;
    setBusyOrderId(orderId);
    setActionError('');
    try {
      await apiClient.updateVendorOrderStatus(
        activeVendorId,
        orderId,
        nextStatus,
        accessToken
      );
      await loadVendorOrders();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Failed to update order status.');
    } finally {
      setBusyOrderId('');
    }
  };

  const handleAssignRunner = async (orderId, runnerId) => {
    if (!accessToken || !activeVendorId || !runnerId || busyOrderId) return;
    setBusyOrderId(orderId);
    setActionError('');
    try {
      await apiClient.assignRunner(orderId, runnerId, accessToken);
      await loadVendorOrders();
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Failed to assign runner.');
    } finally {
      setBusyOrderId('');
    }
  };

  const handleSelectRunner = (orderId, runnerId) => {
    setSelectedRunnerByOrder((prev) => ({ ...prev, [orderId]: runnerId }));
  };

  const handleUpdateMenuItem = async (itemId, payload) => {
    if (!accessToken || !activeVendorId || busyMenuItemId) return;
    setBusyMenuItemId(itemId);
    setActionError('');
    try {
      await apiClient.updateVendorMenuItem(activeVendorId, itemId, payload, accessToken);
      await loadVendorOrders({ silent: true });
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Failed to update menu stock.');
    } finally {
      setBusyMenuItemId('');
    }
  };

  const immediateOrders = ordersData?.immediate_orders || [];
  const scheduledOrders = ordersData?.scheduled_orders || [];

  if (authStatus === 'checking' && !isAuthenticated) {
    return (
      <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#46534D]">
        Checking your vendor session...
      </div>
    );
  }

  if (!isVendorAuthorized) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Vendor Kitchen Board"
          subtitle="Authenticated food vendor or venue administrator sign-in is required."
        />
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center space-y-3">
          <h2 className="font-display text-lg font-bold text-[#18221D]">
            {isAuthenticated
              ? `Role '${user?.role}' cannot manage kitchen orders`
              : 'Vendor Sign-In Required'}
          </h2>
          <p className="text-sm text-[#46534D]">
            Sign in with a kitchen vendor or administrator account to accept orders and dispatch runners.
          </p>
          <Link
            to="/login?redirect=/vendor"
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
        title="Vendor Kitchen Board"
        subtitle="Manage incoming and scheduled SeatServe orders, kitchen preparation, and runner handoff."
        action={
          <button
            type="button"
            disabled={isLoadingOrders || !activeVendorId}
            onClick={loadVendorOrders}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#D5DDD6] bg-white px-3.5 py-2 text-sm font-semibold text-[#18221D] transition hover:bg-[#FAFAF7] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] cursor-pointer disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RefreshCw
              className={`h-4 w-4 ${isLoadingOrders ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            Refresh
          </button>
        }
      />

      <div className="flex flex-col gap-4 rounded-xl border border-[#E3E6E1] bg-white p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
            <Store className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <label
              htmlFor="vendor-kitchen-select"
              className="block text-xs font-semibold uppercase tracking-wide text-[#526059]"
            >
              Active Kitchen ({user?.role === 'admin' ? 'Admin View' : 'Authenticated'})
            </label>
            <select
              id="vendor-kitchen-select"
              value={activeVendorId}
              disabled={isLoadingVenue || vendors.length === 0 || user?.role === 'vendor'}
              onChange={(e) => setSelectedVendorId(e.target.value)}
              className="mt-1 min-h-[44px] w-full rounded-lg border border-[#D5DDD6] bg-[#FAFAF7] px-3 py-1.5 text-sm font-semibold text-[#18221D] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] sm:w-auto"
            >
              {vendors.map((vendor) => (
                <option key={vendor.id} value={vendor.id}>
                  {vendor.name} ({vendor.area})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <VenueSelector compact />
          {activeVendor ? (
            <span className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3 py-2 text-xs font-medium text-[#46534D]">
              Avg prep {activeVendor.avgPrepMins} mins · Demo workspace
            </span>
          ) : null}
        </div>
      </div>

      {/* Status Filter Bar */}
      <div
        className="flex flex-wrap gap-2"
        role="group"
        aria-label="Filter kitchen orders by status"
      >
        {STATUS_FILTERS.map((filter) => {
          const active = statusFilter === filter.id;
          return (
            <button
              key={filter.id}
              type="button"
              onClick={() => setStatusFilter(filter.id)}
              aria-pressed={active}
              className={`min-h-[44px] rounded-lg px-3.5 py-2 text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#142D25] ${
                active
                  ? 'bg-[#142D25] text-[#B9F34D]'
                  : 'border border-[#E3E6E1] bg-white text-[#46534D] hover:bg-[#FAFAF7]'
              }`}
            >
              {filter.label}
            </button>
          );
        })}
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
            onClick={loadVendorOrders}
            className="min-h-[44px] rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white"
          >
            Retry
          </button>
        </div>
      ) : null}

      {isLoadingOrders && !ordersData ? (
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#526059]">
          Loading kitchen orders for {activeVendor?.name || 'selected vendor'}...
        </div>
      ) : null}

      {!isLoadingOrders || ordersData ? (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Immediate Incoming Orders */}
          <section className="space-y-4" aria-labelledby="incoming-orders-heading">
            <div className="flex items-center justify-between">
              <h2
                id="incoming-orders-heading"
                className="font-display text-lg font-bold text-[#18221D]"
              >
                Incoming Orders ({immediateOrders.length})
              </h2>
              <span className="text-xs font-medium text-[#526059]">
                Immediate delivery
              </span>
            </div>

            {immediateOrders.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#D5DDD6] bg-white p-6 text-center text-sm text-[#526059]">
                No immediate orders match this filter right now.
              </div>
            ) : (
              <div className="space-y-4">
                {immediateOrders.map((order) => (
                  <VendorOrderCard
                    key={order.id}
                    order={order}
                    runners={runners}
                    selectedRunnerByOrder={selectedRunnerByOrder}
                    onSelectRunner={handleSelectRunner}
                    onUpdateStatus={handleUpdateStatus}
                    onAssignRunner={handleAssignRunner}
                    busyOrderId={busyOrderId}
                  />
                ))}
              </div>
            )}
          </section>

          {/* Scheduled Orders */}
          <section className="space-y-4" aria-labelledby="scheduled-orders-heading">
            <div className="flex items-center justify-between">
              <h2
                id="scheduled-orders-heading"
                className="flex items-center gap-2 font-display text-lg font-bold text-[#18221D]"
              >
                <CalendarClock className="h-5 w-5 text-[#142D25]" aria-hidden="true" />
                Scheduled Orders ({scheduledOrders.length})
              </h2>
              <span className="text-xs font-medium text-[#526059]">
                Timed IST delivery slots
              </span>
            </div>

            {scheduledOrders.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#D5DDD6] bg-white p-6 text-center text-sm text-[#526059]">
                No scheduled orders match this filter right now.
              </div>
            ) : (
              <div className="space-y-4">
                {scheduledOrders.map((order) => (
                  <VendorOrderCard
                    key={order.id}
                    order={order}
                    runners={runners}
                    selectedRunnerByOrder={selectedRunnerByOrder}
                    onSelectRunner={handleSelectRunner}
                    onUpdateStatus={handleUpdateStatus}
                    onAssignRunner={handleAssignRunner}
                    busyOrderId={busyOrderId}
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      ) : null}

      {/* Concession Stock & Menu Availability Management */}
      {vendorMenuItems.length > 0 ? (
        <section
          aria-labelledby="vendor-stock-heading"
          className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 id="vendor-stock-heading" className="font-display text-base font-bold text-[#18221D]">
                Concession Stock &amp; Menu Availability
              </h2>
              <p className="text-xs text-[#526059]">
                Updates PostgreSQL stock atomically, invalidates Redis cache, and notifies visitors live.
              </p>
            </div>
            <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-1 text-xs font-medium text-[#46534D]">
              {vendorMenuItems.length} items
            </span>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            {vendorMenuItems.map((item) => {
              const itemBusy = busyMenuItemId === item.id;
              return (
                <div
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 text-xs"
                >
                  <div>
                    <p className="font-semibold text-[#18221D]">{item.name}</p>
                    <p className="mt-0.5 text-[#46534D]">
                      {formatCurrency(item.price_inr)} · Stock: <strong>{item.stock_quantity}</strong> ·{' '}
                      {item.is_available && item.stock_quantity > 0 ? 'Available' : 'Unavailable'}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      disabled={itemBusy || item.stock_quantity <= 0}
                      onClick={() =>
                        handleUpdateMenuItem(item.id, {
                          stock_quantity: Math.max(0, item.stock_quantity - 5),
                        })
                      }
                      className="min-h-[36px] rounded border border-[#D8DED9] bg-white px-2.5 py-1 font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-45"
                    >
                      -5 Stock
                    </button>
                    <button
                      type="button"
                      disabled={itemBusy}
                      onClick={() =>
                        handleUpdateMenuItem(item.id, {
                          stock_quantity: item.stock_quantity + 5,
                          is_available: true,
                        })
                      }
                      className="min-h-[36px] rounded border border-[#D8DED9] bg-white px-2.5 py-1 font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer disabled:opacity-45"
                    >
                      +5 Stock
                    </button>
                    <button
                      type="button"
                      disabled={itemBusy}
                      onClick={() =>
                        handleUpdateMenuItem(item.id, {
                          is_available: !item.is_available,
                        })
                      }
                      className={`min-h-[36px] rounded px-2.5 py-1 font-semibold cursor-pointer disabled:opacity-45 ${
                        item.is_available
                          ? 'border border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]'
                          : 'bg-[#142D25] text-white'
                      }`}
                    >
                      {item.is_available ? 'Pause Item' : 'Resume Item'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      ) : null}
    </div>
  );
}
