import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CalendarClock,
  Check,
  Info,
  MapPin,
  Minus,
  Plus,
  QrCode,
  RefreshCw,
  RotateCcw,
  Search,
  ShoppingBag,
  Timer,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import DeliveryLocationSelector from '../components/DeliveryLocationSelector';
import OrderTrackingPreview from '../components/OrderTrackingPreview';
import PageHeader from '../components/PageHeader';
import SmartImage from '../components/SmartImage';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useRealtime, useRealtimeEvents } from '../hooks/useRealtime';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';
import { formatCurrency } from '../utils/formatters';

const ORDER_STEPS = [
  { id: 1, title: 'Choose food' },
  { id: 2, title: 'Delivery spot' },
  { id: 3, title: 'Delivery time' },
  { id: 4, title: 'Review & confirm' },
];

function buildScheduledIstSlots(opensAtIst = '09:00', closesAtIst = '23:30') {
  const [openH, openM] = opensAtIst.split(':').map(Number);
  const [closeH, closeM] = closesAtIst.split(':').map(Number);
  const openTotalMins = openH * 60 + openM;
  const closeTotalMins = closeH * 60 + closeM;

  // Compute current wall-clock in IST (UTC+05:30)
  const nowUtcMs = Date.now();
  const istOffsetMs = 330 * 60 * 1000;
  const nowIst = new Date(nowUtcMs + istOffsetMs);
  const currentDayMins = nowIst.getUTCHours() * 60 + nowIst.getUTCMinutes();

  const slots = [];
  for (let dayOffset = 0; dayOffset <= 1 && slots.length < 4; dayOffset += 1) {
    const baseDate = new Date(nowIst.getTime() + dayOffset * 86400000);
    const yyyy = baseDate.getUTCFullYear();
    const mm = String(baseDate.getUTCMonth() + 1).padStart(2, '0');
    const dd = String(baseDate.getUTCDate()).padStart(2, '0');
    const dayLabel = dayOffset === 0 ? 'Today' : 'Tomorrow';

    // Offer 45-minute intervals inside operating hours that are >= 20 mins ahead
    for (let mins = openTotalMins + 30; mins <= closeTotalMins - 15; mins += 60) {
      if (dayOffset === 0 && mins <= currentDayMins + 20) {
        continue;
      }
      const hh = String(Math.floor(mins / 60)).padStart(2, '0');
      const minStr = String(mins % 60).padStart(2, '0');
      const isoIst = `${yyyy}-${mm}-${dd}T${hh}:${minStr}:00+05:30`;
      slots.push({
        id: isoIst,
        iso: isoIst,
        label: `${dayLabel} · ${hh}:${minStr} IST`,
      });
      if (slots.length >= 4) break;
    }
  }
  return slots;
}

function generateIdempotencyKey() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return `idem-${crypto.randomUUID()}`;
  }
  return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function FoodDrinksPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const {
    selectedVenue,
    selectedLocation,
    deliveryNote,
    setDeliveryNote,
    activeOrderId,
    setActiveOrderId,
    activeCheckoutRef,
    setActiveCheckoutRef,
    cart,
    cartEntries,
    cartGroups,
    cartTotalCount,
    cartSubtotal,
    updateCartItem,
    clearVenueCart,
    retryLoad,
  } = useVenue();

  const [activeTab, setActiveTab] = useState('order');
  const [step, setStep] = useState(1);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedVendorId, setSelectedVendorId] = useState('all');
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [showQrScannerNotice, setShowQrScannerNotice] = useState(false);

  // Step 3: Delivery timing
  const scheduledSlots = useMemo(
    () => buildScheduledIstSlots(selectedVenue.opensAtIst, selectedVenue.closesAtIst),
    [selectedVenue.opensAtIst, selectedVenue.closesAtIst]
  );
  const [deliveryMode, setDeliveryMode] = useState('immediate');
  const [selectedScheduledIso, setSelectedScheduledIso] = useState('');

  // Step 4: Checkout & Idempotency
  const [reviewConfirmed, setReviewConfirmed] = useState(false);
  const [idempotencyKey, setIdempotencyKey] = useState(() => generateIdempotencyKey());
  const [submittingOrder, setSubmittingOrder] = useState(false);
  const [issuingPass, setIssuingPass] = useState(false);
  const [checkoutError, setCheckoutError] = useState('');

  // Order Tracking & History
  const [orders, setOrders] = useState([]);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [ordersError, setOrdersError] = useState('');
  const [cancellingOrderId, setCancellingOrderId] = useState(null);

  const authUserId = user?.id || null;
  const authVenueId = selectedVenue.id;
  const { isLive } = useRealtime();

  const activeScheduledIso =
    scheduledSlots.some((s) => s.iso === selectedScheduledIso)
      ? selectedScheduledIso
      : scheduledSlots[0]?.iso || '';

  const activeScheduledLabel =
    deliveryMode === 'immediate'
      ? 'Deliver as soon as possible (~12–16 min)'
      : scheduledSlots.find((s) => s.iso === activeScheduledIso)?.label || 'Scheduled delivery';

  const fetchOrders = useCallback(
    async ({ silent = false } = {}) => {
      if (!isAuthenticated || !accessToken || !authUserId) return;
      if (!silent) {
        setOrdersLoading(true);
      }
      setOrdersError('');
      try {
        const list = await apiClient.listOrders(
          { venueId: authVenueId, userId: authUserId },
          accessToken
        );
        setOrders(list);
      } catch (err) {
        if (err?.status === 401) {
          handleUnauthorized();
          return;
        }
        setOrdersError(err?.message || 'Could not load your orders.');
      } finally {
        if (!silent) {
          setOrdersLoading(false);
        }
      }
    },
    [isAuthenticated, accessToken, authVenueId, authUserId, handleUnauthorized]
  );

  useEffect(() => {
    if (activeTab !== 'track' || !isAuthenticated) return undefined;
    const timer = window.setTimeout(() => {
      fetchOrders();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [activeTab, isAuthenticated, fetchOrders]);

  const trackedCheckoutOrders = useMemo(() => {
    if (orders.length === 0) return [];
    if (activeCheckoutRef) {
      const checkoutMatches = orders.filter(
        (o) => o.checkout_reference === activeCheckoutRef
      );
      if (checkoutMatches.length > 0) return checkoutMatches;
    }
    if (activeOrderId) {
      const match = orders.find((o) => o.id === activeOrderId);
      if (match) {
        if (match.checkout_reference) {
          return orders.filter(
            (o) => o.checkout_reference === match.checkout_reference
          );
        }
        return [match];
      }
    }
    const latest = orders[0];
    if (latest.checkout_reference) {
      return orders.filter(
        (o) => o.checkout_reference === latest.checkout_reference
      );
    }
    return [latest];
  }, [orders, activeOrderId, activeCheckoutRef]);

  const activeTrackedCheckoutRef =
    trackedCheckoutOrders[0]?.checkout_reference || null;
  const trackedCombinedTotal = trackedCheckoutOrders.reduce(
    (sum, ord) => sum + Number(ord.total_inr || 0),
    0
  );
  const trackedOrderIds = useMemo(
    () => new Set(trackedCheckoutOrders.map((o) => o.id)),
    [trackedCheckoutOrders]
  );

  const isTrackedOrderTerminal =
    trackedCheckoutOrders.length === 0 ||
    trackedCheckoutOrders.every(
      (o) => o.status === 'delivered' || o.status === 'cancelled'
    );

  useRealtimeEvents(
    ['order.created', 'order.status_changed', 'order.ready', 'runner.assigned'],
    () => {
      if (isAuthenticated && activeTab === 'track') {
        fetchOrders({ silent: true });
      }
    }
  );

  useRealtimeEvents(['menu.availability_changed'], () => {
    if (typeof retryLoad === 'function') {
      retryLoad();
    }
  });

  // Sync missed updates when WebSocket becomes live while tracking an active order
  useEffect(() => {
    if (activeTab !== 'track' || !isAuthenticated || !isLive) {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      fetchOrders({ silent: true });
    }, 50);
    return () => window.clearTimeout(timer);
  }, [activeTab, isAuthenticated, isLive, fetchOrders]);

  // Fallback 10-second polling when WebSockets disconnect or before connection opens
  useEffect(() => {
    if (activeTab !== 'track' || isTrackedOrderTerminal || isLive) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      fetchOrders({ silent: true });
    }, 10000);
    return () => window.clearInterval(timer);
  }, [activeTab, isTrackedOrderTerminal, isLive, fetchOrders]);

  const categories = [
    'All',
    ...Array.from(new Set(selectedVenue.menuItems.map((item) => item.category))),
  ];

  const normalizedSearch = searchQuery.trim().toLowerCase();
  const visibleItems = selectedVenue.menuItems.filter((item) => {
    const matchesVendor =
      selectedVendorId === 'all' || item.vendorId === selectedVendorId;
    const matchesCategory =
      selectedCategory === 'All' || item.category === selectedCategory;
    const matchesSearch =
      !normalizedSearch ||
      item.name.toLowerCase().includes(normalizedSearch) ||
      item.vendorName.toLowerCase().includes(normalizedSearch) ||
      item.description.toLowerCase().includes(normalizedSearch);
    return matchesVendor && matchesCategory && matchesSearch;
  });

  const resetMenuFilters = () => {
    setSearchQuery('');
    setSelectedVendorId('all');
    setSelectedCategory('All');
  };

  const handlePlaceOrder = async () => {
    if (!isAuthenticated || !accessToken || !authUserId) {
      setCheckoutError('Please sign in to complete your SeatServe order. Your tray is saved.');
      return;
    }
    if (!reviewConfirmed || cartEntries.length === 0 || submittingOrder) {
      return;
    }

    setSubmittingOrder(true);
    setCheckoutError('');

    try {
      const payload = {
        venue_id: selectedVenue.id,
        user_id: authUserId,
        delivery_location_id: selectedLocation.id,
        delivery_mode: deliveryMode,
        scheduled_at: deliveryMode === 'scheduled' ? activeScheduledIso : null,
        customer_note: deliveryNote,
        idempotency_key: idempotencyKey,
        items: cartEntries.map((entry) => ({
          menu_item_id: entry.id,
          quantity: entry.qty,
        })),
      };

      const checkout = await apiClient.createCheckout(
        payload,
        accessToken,
        idempotencyKey
      );

      clearVenueCart();
      setReviewConfirmed(false);
      setIdempotencyKey(generateIdempotencyKey());
      setActiveCheckoutRef(checkout.checkout_reference);
      setActiveOrderId(checkout.orders[0]?.id || null);
      const createdIds = new Set(checkout.orders.map((o) => o.id));
      setOrders((prev) => [
        ...checkout.orders,
        ...prev.filter((o) => !createdIds.has(o.id)),
      ]);
      setStep(1);
      setActiveTab('track');
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setCheckoutError(
        err?.message || 'Unable to place your order right now. Please try again.'
      );
    } finally {
      setSubmittingOrder(false);
    }
  };

  const handleCancelOrder = async (orderId) => {
    if (!accessToken) return;
    setCancellingOrderId(orderId);
    setOrdersError('');
    try {
      const updated = await apiClient.cancelOrder(orderId, accessToken);
      setOrders((prev) => prev.map((o) => (o.id === updated.id ? updated : o)));
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setOrdersError(err?.message || 'Could not cancel this order.');
    } finally {
      setCancellingOrderId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Food & Drinks"
        subtitle={`Order in four simple steps and get food delivered at ${selectedVenue.name}.`}
        action={
          <div className="inline-flex rounded-lg border border-[#E3E6E1] bg-white p-1">
            <button
              type="button"
              onClick={() => setActiveTab('order')}
              className={`min-h-[44px] rounded-md px-4 py-2 text-xs font-semibold cursor-pointer ${
                activeTab === 'order'
                  ? 'bg-[#142D25] text-white'
                  : 'text-[#46534D] hover:bg-[#F2F4F0]'
              }`}
            >
              Order Food
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('track')}
              className={`min-h-[44px] rounded-md px-4 py-2 text-xs font-semibold cursor-pointer ${
                activeTab === 'track'
                  ? 'bg-[#142D25] text-white'
                  : 'text-[#46534D] hover:bg-[#F2F4F0]'
              }`}
            >
              Track Order
            </button>
          </div>
        }
      />

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <VenueSelector compact />
        <span className="inline-flex w-fit items-center gap-2 rounded-full border border-[#B9F34D] bg-[#F1FCE0] px-3 py-1.5 text-xs font-semibold text-[#142D25]">
          <Timer className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
          Est. ~{selectedVenue.timeSaved.minutesSaved} mins saved vs. waiting in line (Sample)
        </span>
      </div>

      {activeTab === 'track' ? (
        authStatus === 'checking' && !isAuthenticated ? (
          <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#46534D]">
            Checking your session and loading orders...
          </div>
        ) : !isAuthenticated ? (
          <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center space-y-3">
            <h2 className="font-display text-lg font-bold text-[#18221D]">
              Sign in to track your orders
            </h2>
            <p className="text-sm text-[#46534D]">
              Order status and delivery history are tied to your authenticated visitor account.
            </p>
            <Link
              to="/login?redirect=/food"
              className="inline-flex min-h-[44px] items-center rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-semibold text-white"
            >
              Sign In
            </Link>
          </div>
        ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs text-[#46534D]">
              {isTrackedOrderTerminal
                ? 'Showing latest database order record.'
                : 'Checking for kitchen and runner updates every 10 seconds.'}
            </p>
            <button
              type="button"
              onClick={() => fetchOrders()}
              disabled={ordersLoading}
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg border border-[#E3E6E1] bg-white px-3 py-1.5 text-xs font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${ordersLoading ? 'animate-spin' : ''}`} strokeWidth={1.75} aria-hidden="true" />
              Refresh status
            </button>
          </div>

          {ordersError ? (
            <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-4 text-xs text-[#7A2A18]">
              <span className="inline-flex items-center gap-2 font-medium">
                <AlertTriangle className="h-4 w-4 shrink-0" strokeWidth={2} aria-hidden="true" />
                {ordersError}
              </span>
              <button
                type="button"
                onClick={() => fetchOrders()}
                className="min-h-[36px] rounded-md bg-[#7A2A18] px-3 py-1 font-semibold text-white cursor-pointer"
              >
                Try again
              </button>
            </div>
          ) : null}

          {ordersLoading && orders.length === 0 ? (
            <div className="rounded-xl border border-[#E3E6E1] bg-white p-8 text-center text-sm text-[#46534D]">
              Loading your orders...
            </div>
          ) : trackedCheckoutOrders.length > 0 ? (
            <>
              {trackedCheckoutOrders.length > 1 && activeTrackedCheckoutRef ? (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#C9DEC3] bg-[#F1FCE0] px-5 py-3.5 text-sm text-[#142D25]">
                  <div>
                    <p className="font-display font-bold">
                      Checkout {activeTrackedCheckoutRef} · {trackedCheckoutOrders.length} kitchen orders
                    </p>
                    <p className="text-xs text-[#2B4E3C]">
                      Each kitchen prepares and dispatches its items independently to {trackedCheckoutOrders[0].delivery_location_short}.
                    </p>
                  </div>
                  <span className="font-display text-base font-bold">
                    Combined Total: {formatCurrency(trackedCombinedTotal)}
                  </span>
                </div>
              ) : null}

              <div className="space-y-4">
                {trackedCheckoutOrders.map((ord) => (
                  <OrderTrackingPreview
                    key={ord.id}
                    order={ord}
                    onCancelOrder={handleCancelOrder}
                    isCancelling={cancellingOrderId === ord.id}
                  />
                ))}
              </div>

              {orders.length > 1 ? (
                <section aria-label="Order history" className="rounded-xl border border-[#E3E6E1] bg-white p-5">
                  <h2 className="font-display text-base font-bold text-[#18221D]">
                    Order History at {selectedVenue.name}
                  </h2>
                  <div className="mt-3 space-y-2">
                    {orders.map((ord) => {
                      const isSelected = trackedOrderIds.has(ord.id);
                      return (
                        <button
                          key={ord.id}
                          type="button"
                          onClick={() => {
                            setActiveOrderId(ord.id);
                            setActiveCheckoutRef(ord.checkout_reference || null);
                          }}
                          className={`flex min-h-[48px] w-full flex-wrap items-center justify-between gap-2 rounded-lg border px-4 py-2.5 text-left text-xs transition-colors cursor-pointer ${
                            isSelected
                              ? 'border-[#142D25] bg-[#F1FCE0]'
                              : 'border-[#E3E6E1] bg-[#FAFAF7] hover:bg-[#F2F4F0]'
                          }`}
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono font-bold text-[#142D25]">
                              {ord.order_reference}
                            </span>
                            {ord.checkout_reference ? (
                              <span className="rounded border border-[#D5DDD6] bg-white px-1.5 py-0.5 font-mono text-[11px] font-medium text-[#46534D]">
                                {ord.checkout_reference}
                              </span>
                            ) : null}
                            <span className="font-medium text-[#18221D]">
                              {ord.vendor_name} · {ord.scheduled_for_label}
                            </span>
                          </div>
                          <div className="flex items-center gap-3">
                            <span className="font-semibold text-[#18221D]">
                              {formatCurrency(ord.total_inr)}
                            </span>
                            <span className="rounded border border-[#E3E6E1] bg-white px-2 py-0.5 font-semibold text-[#142D25]">
                              {ord.status_label}
                            </span>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </section>
              ) : null}
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-[#CBD2CC] bg-white p-8 text-center">
              <UtensilsCrossed className="mx-auto h-7 w-7 text-[#46534D]" strokeWidth={1.5} aria-hidden="true" />
              <h2 className="mt-2 font-display text-base font-bold text-[#18221D]">
                No orders yet at {selectedVenue.name}
              </h2>
              <p className="mt-1 text-sm text-[#46534D]">
                Pick a dish from the menu to place a demonstration order.
              </p>
              <button
                type="button"
                onClick={() => setActiveTab('order')}
                className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
              >
                Browse menu
              </button>
            </div>
          )}
        </div>
        )
      ) : (
        <>
          {/* 4-Step Ordering Stepper */}
          <nav aria-label="Food ordering steps" className="rounded-xl border border-[#E3E6E1] bg-white p-3 sm:p-4">
            <ol className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {ORDER_STEPS.map((s) => {
                const isActive = step === s.id;
                const isComplete = step > s.id;
                return (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => setStep(s.id)}
                      aria-current={isActive ? 'step' : undefined}
                      className={`flex min-h-[44px] w-full items-center gap-2.5 rounded-lg border px-3 py-2 text-left text-xs font-semibold transition-colors cursor-pointer ${
                        isActive
                          ? 'border-[#142D25] bg-[#142D25] text-white'
                          : isComplete
                            ? 'border-[#B9F34D] bg-[#F1FCE0] text-[#142D25]'
                            : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#46534D] hover:bg-[#F2F4F0]'
                      }`}
                    >
                      <span
                        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                          isActive
                            ? 'bg-[#B9F34D] text-[#142D25]'
                            : isComplete
                              ? 'bg-[#142D25] text-[#B9F34D]'
                              : 'border border-[#D8DED9] bg-white text-[#18221D]'
                        }`}
                      >
                        {isComplete ? <Check className="h-3.5 w-3.5" strokeWidth={2.5} aria-hidden="true" /> : s.id}
                      </span>
                      <span className="truncate">{s.title}</span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </nav>

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-5 lg:col-span-8">
              {step === 1 ? (
                <section aria-label="Step 1: Choose food" className="space-y-4">
                  <div className="space-y-3 rounded-xl border border-[#E3E6E1] bg-white p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#46534D]">
                      <span>
                        Mix dishes across any kitchens — we&apos;ll coordinate each kitchen automatically at checkout.
                      </span>
                      {cartGroups.length > 0 ? (
                        <span className="rounded-full bg-[#F1FCE0] px-2.5 py-0.5 font-semibold text-[#142D25]">
                          {cartGroups.length} {cartGroups.length === 1 ? 'kitchen' : 'kitchens'} · {cartTotalCount} {cartTotalCount === 1 ? 'item' : 'items'}
                        </span>
                      ) : null}
                    </div>

                    <div className="relative">
                      <label htmlFor="menu-search" className="sr-only">
                        Search dishes or kitchens
                      </label>
                      <Search
                        className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#46534D]"
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      <input
                        id="menu-search"
                        type="search"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        placeholder="Search dishes, drinks, or kitchens..."
                        className="min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] pl-10 pr-10 text-sm text-[#18221D] placeholder:text-[#5B6862] focus:border-[#142D25] focus:bg-white focus:outline-none"
                      />
                      {searchQuery ? (
                        <button
                          type="button"
                          onClick={() => setSearchQuery('')}
                          aria-label="Clear search"
                          className="absolute right-2 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-md text-[#46534D] hover:bg-[#F2F4F0] cursor-pointer"
                        >
                          <X className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                        </button>
                      ) : null}
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => setSelectedVendorId('all')}
                        className={`min-h-[44px] rounded-full border px-3.5 py-1.5 text-xs font-medium cursor-pointer ${
                          selectedVendorId === 'all'
                            ? 'border-[#142D25] bg-[#142D25] text-white'
                            : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D] hover:bg-[#F2F4F0]'
                        }`}
                      >
                        All Kitchens
                      </button>
                      {selectedVenue.vendors.map((vendor) => (
                        <button
                          key={vendor.id}
                          type="button"
                          onClick={() => setSelectedVendorId(vendor.id)}
                          className={`min-h-[44px] rounded-full border px-3.5 py-1.5 text-xs font-medium cursor-pointer ${
                            selectedVendorId === vendor.id
                              ? 'border-[#142D25] bg-[#142D25] text-white'
                              : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D] hover:bg-[#F2F4F0]'
                          }`}
                        >
                          {vendor.name} (~{vendor.avgPrepMins} min)
                        </button>
                      ))}
                    </div>

                    <div className="flex flex-wrap gap-2">
                      {categories.map((category) => (
                        <button
                          key={category}
                          type="button"
                          onClick={() => setSelectedCategory(category)}
                          className={`min-h-[44px] rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                            selectedCategory === category
                              ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                              : 'border-[#E3E6E1] bg-white text-[#46534D] hover:bg-[#FAFAF7]'
                          }`}
                        >
                          {category}
                        </button>
                      ))}
                    </div>
                  </div>

                  {visibleItems.length === 0 ? (
                    <div className="rounded-xl border border-dashed border-[#CBD2CC] bg-white p-8 text-center">
                      <UtensilsCrossed className="mx-auto h-7 w-7 text-[#46534D]" strokeWidth={1.5} aria-hidden="true" />
                      <h2 className="mt-2 font-display text-base font-bold text-[#18221D]">
                        No dishes match your search
                      </h2>
                      <p className="mt-1 text-sm text-[#46534D]">
                        Try clearing your search or showing all kitchens.
                      </p>
                      <button
                        type="button"
                        onClick={resetMenuFilters}
                        className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32] cursor-pointer"
                      >
                        <RotateCcw className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                        Show all dishes
                      </button>
                    </div>
                  ) : (
                    <div className="grid gap-5 sm:grid-cols-2">
                      {visibleItems.map((item) => {
                        const qty = cart[item.id] || 0;
                        const stockQty = item.stockQuantity ?? 40;
                        const isSoldOut = !item.isAvailable || stockQty <= 0;
                        const atStockCap = qty >= stockQty;
                        return (
                          <article
                            key={item.id}
                            className="flex flex-col overflow-hidden rounded-xl border border-[#E3E6E1] bg-white"
                          >
                            <div className="relative h-44 w-full overflow-hidden bg-[#F2F4F0]">
                              <SmartImage
                                src={item.image}
                                alt={item.name}
                                className="h-full w-full object-cover"
                              />
                              <span className="absolute bottom-2.5 left-2.5 rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-[#18221D]">
                                ~{item.prepTimeMins} min prep
                              </span>
                              <span className="absolute right-2.5 top-2.5 rounded-full bg-[#142D25]/90 px-2.5 py-1 text-xs font-medium text-white">
                                {item.dietary}
                              </span>
                            </div>

                            <div className="flex flex-1 flex-col justify-between p-4">
                              <div>
                                <div className="flex items-center justify-between gap-2">
                                  <p className="text-xs font-medium text-[#46534D]">
                                    {item.vendorName} · {item.category}
                                  </p>
                                  <span
                                    className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                      isSoldOut
                                        ? 'border border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]'
                                        : stockQty <= 5
                                          ? 'border border-[#E6D5A7] bg-[#FFF8E6] text-[#6B4E08]'
                                          : 'border border-[#E3E6E1] bg-[#FAFAF7] text-[#46534D]'
                                    }`}
                                  >
                                    {isSoldOut
                                      ? 'Sold out'
                                      : stockQty <= 5
                                        ? `Only ${stockQty} left`
                                        : `${stockQty} available`}
                                  </span>
                                </div>
                                <h2 className="mt-1 font-display text-base font-bold text-[#18221D]">
                                  {item.name}
                                </h2>
                                <p className="mt-1 text-xs leading-relaxed text-[#46534D]">
                                  {item.description}
                                </p>
                              </div>

                              <div className="mt-4 flex items-center justify-between border-t border-[#E3E6E1] pt-3">
                                <span className="font-display text-base font-bold text-[#142D25]">
                                  {formatCurrency(item.price)}
                                </span>

                                {qty === 0 ? (
                                  <button
                                    type="button"
                                    disabled={isSoldOut}
                                    onClick={() => updateCartItem(item.id, 1)}
                                    className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32] cursor-pointer disabled:cursor-not-allowed disabled:opacity-45"
                                  >
                                    <Plus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                                    {isSoldOut ? 'Unavailable' : 'Add'}
                                  </button>
                                ) : (
                                  <div className="inline-flex items-center gap-2 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-1">
                                    <button
                                      type="button"
                                      aria-label={`Remove one ${item.name}`}
                                      onClick={() => updateCartItem(item.id, -1)}
                                      className="flex h-10 w-10 items-center justify-center rounded-md border border-[#E3E6E1] bg-white text-[#18221D] cursor-pointer"
                                    >
                                      <Minus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                                    </button>
                                    <span className="min-w-[1.5rem] text-center text-sm font-bold">
                                      {qty}
                                    </span>
                                    <button
                                      type="button"
                                      aria-label={`Add one ${item.name}`}
                                      disabled={atStockCap}
                                      onClick={() => updateCartItem(item.id, 1)}
                                      className="flex h-10 w-10 items-center justify-center rounded-md bg-[#142D25] text-white cursor-pointer disabled:cursor-not-allowed disabled:opacity-45"
                                    >
                                      <Plus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                                    </button>
                                  </div>
                                )}
                              </div>
                            </div>
                          </article>
                        );
                      })}
                    </div>
                  )}

                  <div className="flex justify-end">
                    <button
                      type="button"
                      onClick={() => setStep(2)}
                      className="inline-flex min-h-[48px] items-center gap-2 rounded-lg bg-[#B9F34D] px-5 py-2.5 text-sm font-bold text-[#142D25] hover:brightness-95 cursor-pointer"
                    >
                      Next: Choose delivery spot
                      <ArrowRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                    </button>
                  </div>
                </section>
              ) : null}

              {step === 2 ? (
                <section aria-label="Step 2: Choose delivery location" className="space-y-5 rounded-xl border border-[#E3E6E1] bg-white p-5 sm:p-6">
                  <div>
                    <h2 className="font-display text-lg font-bold text-[#18221D]">
                      Where should we bring your order?
                    </h2>
                    <p className="mt-1 text-sm text-[#46534D]">
                      Pick your spot below or use the QR scanner option when available at the venue.
                    </p>
                  </div>

                  <DeliveryLocationSelector />

                  <div className="rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4">
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex items-start gap-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[#E3E6E1] bg-white text-[#142D25]">
                          <QrCode className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-[#18221D]">
                            Scan seat or table QR code
                          </p>
                          <p className="text-xs text-[#46534D]">
                            Prepared for QR stickers on seats, cabanas, and loungers.
                          </p>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setShowQrScannerNotice((prev) => !prev)}
                        className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg border border-[#142D25] bg-white px-4 py-2 text-xs font-semibold text-[#142D25] hover:bg-[#F2F4F0] cursor-pointer"
                      >
                        <QrCode className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                        Scan spot QR
                      </button>
                    </div>

                    {showQrScannerNotice ? (
                      <p className="mt-3 rounded-lg border border-[#E6D5A7] bg-[#FDF9EC] p-3 text-xs text-[#5C4612]">
                        QR camera scanning will be enabled in a future update. Please select your delivery spot manually above.
                      </p>
                    ) : null}
                  </div>

                  <div>
                    <label htmlFor="delivery-note" className="block text-xs font-semibold text-[#18221D]">
                      Optional delivery instructions
                    </label>
                    <input
                      id="delivery-note"
                      type="text"
                      maxLength={255}
                      value={deliveryNote}
                      onChange={(e) => setDeliveryNote(e.target.value)}
                      placeholder="Example: Wearing a blue cap, near the aisle stairs"
                      className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3.5 text-sm text-[#18221D] placeholder:text-[#5B6862] focus:border-[#142D25] focus:bg-white focus:outline-none"
                    />
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E6E1] pt-4">
                    <button
                      type="button"
                      onClick={() => setStep(1)}
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-4 py-2 text-sm font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer"
                    >
                      <ArrowLeft className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                      Back to menu
                    </button>
                    <button
                      type="button"
                      onClick={() => setStep(3)}
                      className="inline-flex min-h-[48px] items-center gap-2 rounded-lg bg-[#B9F34D] px-5 py-2.5 text-sm font-bold text-[#142D25] hover:brightness-95 cursor-pointer"
                    >
                      Next: Choose delivery time
                      <ArrowRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                    </button>
                  </div>
                </section>
              ) : null}

              {step === 3 ? (
                <section aria-label="Step 3: Choose delivery time" className="space-y-5 rounded-xl border border-[#E3E6E1] bg-white p-5 sm:p-6">
                  <div>
                    <h2 className="font-display text-lg font-bold text-[#18221D]">
                      When would you like your food?
                    </h2>
                    <p className="mt-1 text-sm text-[#46534D]">
                      Operating hours at {selectedVenue.name}: {selectedVenue.opensAtIst}–{selectedVenue.closesAtIst} IST
                    </p>
                  </div>

                  <div className="space-y-3" role="radiogroup" aria-label="Delivery mode">
                    <button
                      type="button"
                      role="radio"
                      aria-checked={deliveryMode === 'immediate'}
                      onClick={() => setDeliveryMode('immediate')}
                      className={`flex min-h-[56px] w-full items-center justify-between rounded-xl border p-4 text-left transition-colors cursor-pointer ${
                        deliveryMode === 'immediate'
                          ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                          : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D] hover:bg-[#F2F4F0]'
                      }`}
                    >
                      <span className="flex items-center gap-3">
                        <Timer className="h-5 w-5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                        <span>
                          <span className="block text-sm font-bold">Deliver as soon as possible</span>
                          <span className="block text-xs text-[#46534D]">
                            Prepared immediately (~12–16 minutes)
                          </span>
                        </span>
                      </span>
                      <span
                        className={`flex h-6 w-6 items-center justify-center rounded-full border ${
                          deliveryMode === 'immediate'
                            ? 'border-[#142D25] bg-[#142D25] text-[#B9F34D]'
                            : 'border-[#CBD2CC] bg-white'
                        }`}
                      >
                        {deliveryMode === 'immediate' ? <Check className="h-3.5 w-3.5" strokeWidth={2.5} aria-hidden="true" /> : null}
                      </span>
                    </button>

                    <button
                      type="button"
                      role="radio"
                      aria-checked={deliveryMode === 'scheduled'}
                      onClick={() => setDeliveryMode('scheduled')}
                      className={`flex min-h-[56px] w-full items-center justify-between rounded-xl border p-4 text-left transition-colors cursor-pointer ${
                        deliveryMode === 'scheduled'
                          ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                          : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D] hover:bg-[#F2F4F0]'
                      }`}
                    >
                      <span className="flex items-center gap-3">
                        <CalendarClock className="h-5 w-5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                        <span>
                          <span className="block text-sm font-bold">Schedule for later (IST)</span>
                          <span className="block text-xs text-[#46534D]">
                            Choose an upcoming break time within venue hours
                          </span>
                        </span>
                      </span>
                      <span
                        className={`flex h-6 w-6 items-center justify-center rounded-full border ${
                          deliveryMode === 'scheduled'
                            ? 'border-[#142D25] bg-[#142D25] text-[#B9F34D]'
                            : 'border-[#CBD2CC] bg-white'
                        }`}
                      >
                        {deliveryMode === 'scheduled' ? <Check className="h-3.5 w-3.5" strokeWidth={2.5} aria-hidden="true" /> : null}
                      </span>
                    </button>
                  </div>

                  {deliveryMode === 'scheduled' ? (
                    <div className="space-y-2 rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4">
                      <p className="text-xs font-semibold text-[#18221D]">
                        Select a scheduled IST time slot
                      </p>
                      <div className="flex flex-wrap gap-2">
                        {scheduledSlots.map((slot) => {
                          const active = slot.iso === activeScheduledIso;
                          return (
                            <button
                              key={slot.id}
                              type="button"
                              onClick={() => setSelectedScheduledIso(slot.iso)}
                              aria-pressed={active}
                              className={`min-h-[44px] rounded-lg border px-3.5 py-2 text-xs font-semibold cursor-pointer ${
                                active
                                  ? 'border-[#142D25] bg-[#142D25] text-white'
                                  : 'border-[#E3E6E1] bg-white text-[#18221D] hover:bg-[#F2F4F0]'
                              }`}
                            >
                              {slot.label}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ) : null}

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E6E1] pt-4">
                    <button
                      type="button"
                      onClick={() => setStep(2)}
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-4 py-2 text-sm font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer"
                    >
                      <ArrowLeft className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                      Back to location
                    </button>
                    <button
                      type="button"
                      onClick={() => setStep(4)}
                      className="inline-flex min-h-[48px] items-center gap-2 rounded-lg bg-[#B9F34D] px-5 py-2.5 text-sm font-bold text-[#142D25] hover:brightness-95 cursor-pointer"
                    >
                      Next: Review &amp; confirm
                      <ArrowRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                    </button>
                  </div>
                </section>
              ) : null}

              {step === 4 ? (
                <section aria-label="Step 4: Review and confirm" className="space-y-5 rounded-xl border border-[#E3E6E1] bg-white p-5 sm:p-6">
                  <div>
                    <h2 className="font-display text-lg font-bold text-[#18221D]">
                      Review your order
                    </h2>
                    <p className="mt-1 text-sm text-[#46534D]">
                      Final prices are verified on the server from current menu rates.
                    </p>
                  </div>

                  {cartEntries.length === 0 ? (
                    <div className="rounded-xl border border-dashed border-[#CBD2CC] bg-[#FAFAF7] p-6 text-center">
                      <p className="text-sm font-semibold text-[#18221D]">
                        Your tray is empty
                      </p>
                      <p className="mt-1 text-xs text-[#46534D]">
                        Add at least one dish or drink before reviewing your order.
                      </p>
                      <button
                        type="button"
                        onClick={() => setStep(1)}
                        className="mt-3 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
                      >
                        Go to menu
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="space-y-3">
                        {cartGroups.map((group) => (
                          <div
                            key={group.vendorId}
                            className="rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] px-4 py-3"
                          >
                            <div className="flex items-center justify-between border-b border-[#E3E6E1] pb-2 text-xs">
                              <div>
                                <span className="font-display text-sm font-bold text-[#142D25]">
                                  {group.vendorName}
                                </span>
                                {group.vendorArea ? (
                                  <span className="ml-2 text-[#526059]">
                                    · {group.vendorArea}
                                  </span>
                                ) : null}
                              </div>
                              <span className="font-semibold text-[#18221D]">
                                {formatCurrency(group.subtotal)}
                              </span>
                            </div>
                            <ul className="divide-y divide-[#E3E6E1]">
                              {group.items.map((entry) => (
                                <li
                                  key={entry.id}
                                  className="flex items-center justify-between py-2.5 text-sm"
                                >
                                  <div>
                                    <p className="font-semibold text-[#18221D]">
                                      {entry.qty} × {entry.name}
                                    </p>
                                    <p className="text-xs text-[#46534D]">
                                      {formatCurrency(entry.price)} each
                                    </p>
                                  </div>
                                  <span className="font-semibold text-[#18221D]">
                                    {formatCurrency(entry.price * entry.qty)}
                                  </span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ))}
                      </div>

                      <div className="space-y-2 rounded-xl border border-[#E3E6E1] bg-white p-4 text-sm">
                        <div className="flex justify-between text-[#46534D]">
                          <span>Kitchens</span>
                          <span className="font-semibold text-[#18221D]">
                            {cartGroups.length}{' '}
                            {cartGroups.length === 1 ? 'kitchen' : 'kitchens'} (
                            {cartGroups.map((g) => g.vendorName).join(', ')})
                          </span>
                        </div>
                        <div className="flex justify-between text-[#46534D]">
                          <span>Delivery spot</span>
                          <span className="font-semibold text-[#18221D]">
                            {selectedLocation.label}
                          </span>
                        </div>
                        {deliveryNote ? (
                          <div className="flex justify-between text-[#46534D]">
                            <span>Instructions</span>
                            <span className="font-medium text-[#18221D]">{deliveryNote}</span>
                          </div>
                        ) : null}
                        <div className="flex justify-between text-[#46534D]">
                          <span>Delivery time</span>
                          <span className="font-semibold text-[#18221D]">
                            {activeScheduledLabel}
                          </span>
                        </div>
                        <div className="flex justify-between text-[#46534D]">
                          <span>SeatServe delivery</span>
                          <span className="font-semibold text-[#142D25]">Free (Included)</span>
                        </div>
                        <div className="flex justify-between border-t border-[#E3E6E1] pt-3 text-base font-bold text-[#18221D]">
                          <span>Complete Total</span>
                          <span>{formatCurrency(cartSubtotal)}</span>
                        </div>
                      </div>

                      <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 text-xs text-[#46534D]">
                        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                        <p>
                          <strong>Demonstration checkout:</strong>{' '}
                          {cartGroups.length > 1
                            ? 'ARENA360 creates separate kitchen orders under one shared checkout reference so each kitchen prepares only its own dishes and runners can deliver independently. '
                            : 'Orders are saved in the database so you can test tracking, kitchen prep, and runner delivery. '}
                          No real payment or card information is collected.
                        </p>
                      </div>

                      <label className="flex min-h-[44px] items-center gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-sm text-[#18221D] cursor-pointer">
                        <input
                          type="checkbox"
                          checked={reviewConfirmed}
                          onChange={(e) => setReviewConfirmed(e.target.checked)}
                          className="h-5 w-5 accent-[#142D25]"
                        />
                        <span>I confirm my delivery spot and total price ({formatCurrency(cartSubtotal)}).</span>
                      </label>

                      {checkoutError ? (
                        <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E8C5BA] bg-[#FDF3F0] p-3.5 text-xs text-[#7A2A18]">
                          <span className="inline-flex items-start gap-2">
                            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={2} aria-hidden="true" />
                            <span>{checkoutError}</span>
                          </span>
                          {checkoutError.toLowerCase().includes('venue pass') && isAuthenticated ? (
                            <button
                              type="button"
                              disabled={issuingPass}
                              onClick={async () => {
                                if (!accessToken || issuingPass) return;
                                setIssuingPass(true);
                                try {
                                  await apiClient.issueDemoPass(accessToken, selectedVenue.id, false);
                                  setCheckoutError('');
                                } catch (err) {
                                  setCheckoutError(err?.message || 'Unable to issue a demo pass.');
                                } finally {
                                  setIssuingPass(false);
                                }
                              }}
                              className="inline-flex min-h-[36px] items-center rounded-lg bg-[#142D25] px-3 py-1.5 font-semibold text-white cursor-pointer disabled:opacity-60"
                            >
                              {issuingPass ? 'Issuing...' : 'Get a venue pass'}
                            </button>
                          ) : null}
                        </div>
                      ) : null}
                    </>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E6E1] pt-4">
                    <button
                      type="button"
                      onClick={() => setStep(3)}
                      disabled={submittingOrder}
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-4 py-2 text-sm font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer"
                    >
                      <ArrowLeft className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                      Back to timing
                    </button>

                    {!isAuthenticated ? (
                      <Link
                        to="/login?redirect=/food"
                        className="inline-flex min-h-[48px] items-center gap-2 rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#1C3D32]"
                      >
                        Sign in to Place Order
                      </Link>
                    ) : (
                      <button
                        type="button"
                        disabled={!reviewConfirmed || cartEntries.length === 0 || submittingOrder}
                        onClick={handlePlaceOrder}
                        className={`inline-flex min-h-[48px] items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-bold ${
                          !reviewConfirmed || cartEntries.length === 0 || submittingOrder
                            ? 'border border-[#D8DED9] bg-[#F2F4F0] text-[#5B6862] cursor-not-allowed'
                            : 'bg-[#142D25] text-white hover:bg-[#1C3D32] cursor-pointer'
                        }`}
                      >
                        {submittingOrder
                          ? 'Placing order...'
                          : `Place Demo Order (${formatCurrency(cartSubtotal)})`}
                      </button>
                    )}
                  </div>
                </section>
              ) : null}
            </div>

            {/* Persistent Cart Summary Sidebar */}
            <aside className="lg:col-span-4">
              <div className="sticky top-20 space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5">
                <div className="flex items-center justify-between border-b border-[#E3E6E1] pb-3">
                  <div className="flex items-center gap-2">
                    <ShoppingBag className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                    <h2 className="font-display text-base font-bold text-[#18221D]">
                      Your Order
                    </h2>
                  </div>
                  <span className="text-xs font-medium text-[#46534D]">
                    {cartTotalCount} {cartTotalCount === 1 ? 'item' : 'items'}
                  </span>
                </div>

                {cartEntries.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-[#D8DED9] bg-[#FAFAF7] p-4 text-center text-xs text-[#46534D]">
                    No items added yet. Pick dishes from any kitchen in Step 1.
                  </p>
                ) : (
                  <>
                    <div className="space-y-3">
                      {cartGroups.map((group) => (
                        <div
                          key={group.vendorId}
                          className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3"
                        >
                          <div className="flex items-center justify-between border-b border-[#E3E6E1] pb-1.5 text-xs">
                            <span className="font-bold text-[#142D25]">
                              {group.vendorName}
                            </span>
                            <span className="font-semibold text-[#18221D]">
                              {formatCurrency(group.subtotal)}
                            </span>
                          </div>
                          <ul className="divide-y divide-[#E3E6E1] text-sm">
                            {group.items.map((entry) => (
                              <li
                                key={entry.id}
                                className="flex items-center justify-between gap-2 py-2"
                              >
                                <div className="min-w-0 flex-1">
                                  <p className="truncate font-medium text-[#18221D]">
                                    {entry.name}
                                  </p>
                                  <div className="mt-1 flex items-center gap-1.5">
                                    <button
                                      type="button"
                                      aria-label={`Remove one ${entry.name} from tray`}
                                      onClick={() => updateCartItem(entry.id, -1)}
                                      className="flex h-10 w-10 items-center justify-center rounded border border-[#D8DED9] bg-white text-[#18221D] cursor-pointer"
                                    >
                                      <Minus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                                    </button>
                                    <span className="min-w-[1.5rem] text-center text-xs font-bold">
                                      {entry.qty}
                                    </span>
                                    <button
                                      type="button"
                                      aria-label={`Add one ${entry.name} in tray`}
                                      onClick={() => updateCartItem(entry.id, 1)}
                                      className="flex h-10 w-10 items-center justify-center rounded bg-[#142D25] text-white cursor-pointer"
                                    >
                                      <Plus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                                    </button>
                                  </div>
                                </div>
                                <span className="shrink-0 font-semibold text-[#18221D]">
                                  {formatCurrency(entry.price * entry.qty)}
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>

                    <button
                      type="button"
                      onClick={clearVenueCart}
                      className="min-h-[36px] text-xs font-medium text-[#7A2A18] hover:underline cursor-pointer"
                    >
                      Clear tray
                    </button>
                  </>
                )}

                <div className="space-y-2 border-t border-[#E3E6E1] pt-3 text-xs">
                  <div className="flex items-center justify-between gap-2 text-[#46534D]">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                      Spot
                    </span>
                    <span className="font-semibold text-[#18221D]">
                      {selectedLocation.shortLabel}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2 text-[#46534D]">
                    <span>Timing</span>
                    <span className="font-semibold text-[#18221D]">
                      {deliveryMode === 'immediate' ? 'Immediate' : activeScheduledLabel}
                    </span>
                  </div>
                  <div className="flex items-center justify-between pt-1 text-base font-bold text-[#18221D]">
                    <span>Complete Total</span>
                    <span>{formatCurrency(cartSubtotal)}</span>
                  </div>
                </div>

                {step < 4 ? (
                  <button
                    type="button"
                    onClick={() => setStep(4)}
                    disabled={cartEntries.length === 0}
                    className={`min-h-[44px] w-full rounded-lg px-4 py-2.5 text-xs font-bold ${
                      cartEntries.length === 0
                        ? 'border border-[#D8DED9] bg-[#F2F4F0] text-[#5B6862] cursor-not-allowed'
                        : 'bg-[#142D25] text-white hover:bg-[#1C3D32] cursor-pointer'
                    }`}
                  >
                    Jump to Review &amp; Confirm
                  </button>
                ) : null}
              </div>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
