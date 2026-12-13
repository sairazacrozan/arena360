import { useCallback, useEffect, useState } from 'react';
import {
  Accessibility,
  ArrowRight,
  Bus,
  Compass,
  DoorOpen,
  MapPin,
  MessageSquare,
  Minus,
  ParkingCircle,
  Plus,
  Sparkles,
  Ticket,
  Timer,
  UtensilsCrossed,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import CountdownBadge from '../components/CountdownBadge';
import DeliveryLocationSelector from '../components/DeliveryLocationSelector';
import OrderTrackingPreview from '../components/OrderTrackingPreview';
import SecurityBagGuide from '../components/SecurityBagGuide';
import SmartImage from '../components/SmartImage';
import StatusPill from '../components/StatusPill';
import TicketCard from '../components/TicketCard';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useRealtime, useRealtimeEvents } from '../hooks/useRealtime';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';
import {
  formatCurrency,
  getAccessibleEntrance,
  getFriendlyQueueLabel,
  getQueueTone,
  getRecommendedEntrance,
} from '../utils/formatters';

function getHomeRoleLabel(role) {
  if (role === 'gate_staff') return 'Gate Staff';
  if (role === 'admin') return 'Venue Admin';
  if (role === 'vendor') return 'Food Vendor';
  if (role === 'runner') return 'Delivery Runner';
  return 'Visitor';
}

function getHomeWorkspaceRoute(role) {
  if (role === 'admin') return '/admin';
  if (role === 'vendor') return '/vendor';
  if (role === 'runner') return '/runner';
  if (role === 'gate_staff') return '/gate-validation';
  return '/tickets';
}

export default function FanHomePage() {
  const { user, accessToken, isAuthenticated, authStatus } = useAuth();
  const {
    selectedVenue,
    selectedLocation,
    activeOrderId,
    cart,
    cartTotalCount,
    updateCartItem,
  } = useVenue();

  const [latestOrder, setLatestOrder] = useState(null);
  const [visitorPass, setVisitorPass] = useState(null);

  const authUserId = user?.id || null;
  const authRole = user?.role || null;
  const venueId = selectedVenue.id;

  const loadLatestOrder = useCallback(async () => {
    if (!isAuthenticated || !accessToken || !authUserId) {
      setLatestOrder(null);
      return;
    }
    try {
      const list = await apiClient.listOrders(
        { venueId, userId: authUserId },
        accessToken
      );
      if (list.length > 0) {
        const chosen = activeOrderId
          ? list.find((o) => o.id === activeOrderId) || list[0]
          : list[0];
        setLatestOrder(chosen);
      } else {
        setLatestOrder(null);
      }
    } catch {
      // Non-blocking on Home; full error recovery lives on Food & Drinks Track tab
    }
  }, [isAuthenticated, accessToken, authUserId, venueId, activeOrderId]);

  const loadPrimaryPass = useCallback(async () => {
    if (!isAuthenticated || !accessToken || authRole !== 'visitor') {
      setVisitorPass(null);
      return;
    }
    try {
      const list = await apiClient.listTickets(accessToken, venueId);
      setVisitorPass(list[0] || null);
    } catch {
      setVisitorPass(null);
    }
  }, [isAuthenticated, accessToken, authRole, venueId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadLatestOrder();
      loadPrimaryPass();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadLatestOrder, loadPrimaryPass]);

  const { isLive } = useRealtime();

  useRealtimeEvents(['order.created', 'order.status_changed'], () => {
    if (isAuthenticated) {
      loadLatestOrder();
    }
  });

  useEffect(() => {
    if (
      isLive ||
      !latestOrder ||
      latestOrder.status === 'delivered' ||
      latestOrder.status === 'cancelled'
    ) {
      return undefined;
    }
    const timer = window.setInterval(loadLatestOrder, 10000);
    return () => window.clearInterval(timer);
  }, [isLive, latestOrder, loadLatestOrder]);

  const recommendedEntrance = getRecommendedEntrance(selectedVenue);
  const accessibleEntrance = getAccessibleEntrance(selectedVenue);
  const primaryPass = (isAuthenticated && visitorPass) || selectedVenue.passes[0];
  const featuredItems = selectedVenue.menuItems.slice(0, 3);
  const totalEstimatedMinutesSaved =
    selectedVenue.timeSaved.minutesSaved + selectedVenue.gateFlow.timeSavedMins;

  return (
    <div className="space-y-6">
      {/* Compact Venue Selector & Authenticated Profile Bar */}
      <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
        {isAuthenticated && user ? (
          <div className="flex flex-wrap items-center gap-2 text-sm text-[#46534D]">
            <span>
              Welcome, <strong className="font-semibold text-[#18221D]">{user.display_name}</strong>
            </span>
            <span className="rounded-full border border-[#C9DEC3] bg-[#F1FCE0] px-2.5 py-0.5 text-xs font-bold text-[#142D25]">
              {getHomeRoleLabel(user.role)}
            </span>
            {user.role !== 'visitor' ? (
              <Link
                to={getHomeWorkspaceRoute(user.role)}
                className="text-xs font-semibold text-[#142D25] underline hover:no-underline"
              >
                Open workspace
              </Link>
            ) : null}
          </div>
        ) : authStatus === 'checking' ? (
          <p className="text-sm text-[#46534D]">Checking your session...</p>
        ) : (
          <div className="flex flex-wrap items-center gap-2.5 text-sm text-[#46534D]">
            <span>
              Welcome, <strong className="font-semibold text-[#18221D]">Guest</strong>
            </span>
            <Link
              to="/login"
              className="inline-flex min-h-[34px] items-center rounded-lg border border-[#142D25] bg-white px-3 py-1 text-xs font-semibold text-[#142D25] hover:bg-[#F2F4F0]"
            >
              Sign in
            </Link>
          </div>
        )}
        <VenueSelector compact />
      </div>

      {/* Venue Hero with Two Primary Actions */}
      <section
        aria-label="Welcome and main actions"
        className="overflow-hidden rounded-xl border border-[#E3E6E1] bg-[#142D25]"
      >
        <div className="relative">
          <SmartImage
            src={selectedVenue.heroImage}
            alt={selectedVenue.heroAlt}
            className="h-60 w-full object-cover sm:h-72"
          />
          <div className="absolute inset-0 flex flex-col justify-end bg-gradient-to-t from-[#142D25]/95 via-[#142D25]/65 to-[#142D25]/20 p-5 text-white sm:p-8">
            <div className="flex flex-wrap items-center gap-2 text-xs text-[#E5ECE8]">
              <span className="rounded-full bg-[#B9F34D] px-3 py-0.5 font-bold text-[#142D25]">
                {selectedVenue.name}
              </span>
              <span>{selectedVenue.city}</span>
              <span aria-hidden="true">·</span>
              <span>{selectedVenue.hoursDisplay}</span>
            </div>

            <h1 className="mt-2.5 font-display text-3xl font-extrabold tracking-tight sm:text-4xl">
              More memories. Less waiting.
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-[#E5ECE8] sm:text-base">
              Get inside faster, enjoy your favourite food and make the most of every moment.
            </p>
          </div>
        </div>

        {/* Primary Action Bar — Large Touch Targets for One-Handed Mobile Use */}
        <div className="flex flex-col gap-3 border-t border-[#25473C] bg-[#142D25] p-4 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <div className="grid grid-cols-1 gap-2.5 sm:flex sm:flex-wrap sm:items-center">
            <Link
              to="/food"
              className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-lg bg-[#B9F34D] px-5 py-3 text-sm font-bold text-[#142D25] hover:brightness-95"
            >
              <UtensilsCrossed className="h-4 w-4 shrink-0" strokeWidth={2} aria-hidden="true" />
              <span>Order Food{cartTotalCount > 0 ? ` (${cartTotalCount})` : ''}</span>
            </Link>
            <Link
              to="/gates"
              className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-lg border border-[#3B6658] bg-[#1D3F34] px-5 py-3 text-sm font-bold text-white hover:bg-[#244D40]"
            >
              <DoorOpen className="h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={2} aria-hidden="true" />
              <span>Find My Entrance</span>
            </Link>
          </div>

          <span className="inline-flex items-center gap-2 text-xs text-[#DCE6E1]">
            <Timer className="h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={2} aria-hidden="true" />
            <span>
              Est. <strong className="text-white">~{totalEstimatedMinutesSaved} mins</strong> saved today (Sample estimate)
            </span>
          </span>
        </div>
      </section>

      {/* Quick Access Row */}
      <nav aria-label="Quick shortcuts" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { to: '/food', label: 'Active Order', sub: 'Track progress', icon: UtensilsCrossed },
          { to: '/tickets', label: 'My Passes', sub: 'Show entry pass', icon: Ticket },
          { to: '/gates', label: 'Venue Map', sub: 'See entrances', icon: Compass },
          { to: '/shuttle-parking', label: 'Transport', sub: 'Shuttle & car spot', icon: Bus },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.label}
              to={item.to}
              className="flex min-h-[64px] items-center gap-3 rounded-xl border border-[#E3E6E1] bg-white p-3.5 transition-colors hover:bg-[#F2F4F0]"
            >
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F2F4F0] text-[#142D25]">
                <Icon className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              </span>
              <span className="min-w-0">
                <span className="block truncate text-sm font-bold text-[#18221D]">
                  {item.label}
                </span>
                <span className="block truncate text-xs text-[#46534D]">{item.sub}</span>
              </span>
            </Link>
          );
        })}
      </nav>

      {/* Two Equally Prominent Feature Cards: SeatServe & GateFlow */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* SeatServe */}
        <section
          aria-label="SeatServe food delivery"
          className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-6"
        >
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-[#F1FCE0] text-[#142D25]">
                  <UtensilsCrossed className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-[#46534D]">SeatServe</span>
                  <h2 className="font-display text-xl font-bold text-[#18221D]">
                    Hungry? Stay where you are.
                  </h2>
                </div>
              </div>
              <span className="shrink-0 rounded-full border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-1 text-xs font-medium text-[#142D25]">
                ~{selectedVenue.timeSaved.minutesSaved}m saved
              </span>
            </div>

            <p className="text-sm text-[#46534D]">
              We&apos;ll bring your favourites straight to you.
            </p>

            <div className="rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4">
              <DeliveryLocationSelector compact />
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E6E1] pt-4">
            <span className="text-xs text-[#46534D]">
              Spot: <strong className="text-[#18221D]">{selectedLocation.shortLabel}</strong>
            </span>
            <Link
              to="/food"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#B9F34D] px-4 py-2.5 text-sm font-bold text-[#142D25] hover:brightness-95"
            >
              Explore menu
              <ArrowRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
            </Link>
          </div>
        </section>

        {/* GateFlow */}
        <section
          aria-label="GateFlow quickest entrance"
          className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-6"
        >
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-[#F2F4F0] text-[#142D25]">
                  <DoorOpen className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-[#46534D]">GateFlow</span>
                  <h2 className="font-display text-xl font-bold text-[#18221D]">
                    Your quickest way in.
                  </h2>
                </div>
              </div>
              <span className="shrink-0 rounded-full border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-1 text-xs font-medium text-[#142D25]">
                ~{selectedVenue.gateFlow.timeSavedMins}m saved
              </span>
            </div>

            <p className="text-sm text-[#46534D]">
              Find the best entrance and avoid long queues.
            </p>

            <div className="rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-xs text-[#46534D]">Best open entrance for your pass</p>
                  <p className="font-display text-base font-bold text-[#18221D]">
                    {recommendedEntrance.name}
                  </p>
                </div>
                <StatusPill
                  label={`${getFriendlyQueueLabel(recommendedEntrance.status)} · ${recommendedEntrance.waitMinutes}m`}
                  tone={getQueueTone(recommendedEntrance.status)}
                />
              </div>

              <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-[#46534D]">
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                  {recommendedEntrance.detail}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Accessibility className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                  Step-free: {accessibleEntrance.shortName}
                </span>
              </div>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E6E1] pt-4">
            <span className="text-xs text-[#46534D]">
              {selectedVenue.accessPoints.length} entrances checked (Sample)
            </span>
            <Link
              to="/gates"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2.5 text-sm font-bold text-white hover:bg-[#1C3D32]"
            >
              Find my entrance
              <ArrowRight className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
            </Link>
          </div>
        </section>
      </div>

      {/* Popular Food Items with Photography */}
      <section aria-label="Popular food items" className="space-y-4">
        <div className="flex items-end justify-between gap-2">
          <div>
            <h2 className="font-display text-xl font-bold text-[#18221D]">
              Popular at {selectedVenue.name}
            </h2>
            <p className="text-sm text-[#46534D]">
              Freshly prepared and delivered to {selectedLocation.shortLabel}
            </p>
          </div>
          <Link
            to="/food"
            className="inline-flex min-h-[44px] items-center gap-1 text-sm font-semibold text-[#142D25] hover:underline"
          >
            Full menu
            <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          {featuredItems.map((item) => {
            const qty = cart[item.id] || 0;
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
                </div>

                <div className="flex flex-1 flex-col justify-between p-4">
                  <div>
                    <div className="flex items-center justify-between gap-2 text-xs text-[#46534D]">
                      <span className="font-medium">{item.vendorName}</span>
                      <span>{item.dietary}</span>
                    </div>
                    <h3 className="mt-1 font-display text-base font-bold text-[#18221D]">
                      {item.name}
                    </h3>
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
                        onClick={() => updateCartItem(item.id, 1)}
                        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32] cursor-pointer"
                      >
                        <Plus className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                        Add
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
                          onClick={() => updateCartItem(item.id, 1)}
                          className="flex h-10 w-10 items-center justify-center rounded-md bg-[#142D25] text-white cursor-pointer"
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
      </section>

      {/* Active Order Preview + Arena Buddy */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <OrderTrackingPreview order={latestOrder || selectedVenue.sampleOrderTracking} />
        </div>

        <section className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-5">
          <div className="space-y-3">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
                <Sparkles className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              </div>
              <div>
                <h2 className="font-display text-base font-bold text-[#18221D]">
                  Arena Buddy
                </h2>
                <p className="text-xs text-[#46534D]">
                  Your personal day-out helper
                </p>
              </div>
            </div>
            <p className="text-sm leading-relaxed text-[#46534D]">
              Ask about menus, quiet entrances, step-free routes, or when your shuttle leaves.
            </p>
          </div>

          <div className="mt-4 flex items-center justify-between border-t border-[#E3E6E1] pt-4">
            <span className="text-xs text-[#46534D]">Sample Q&amp;A preview</span>
            <Link
              to="/buddy"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32]"
            >
              <MessageSquare className="h-4 w-4 text-[#B9F34D]" strokeWidth={1.75} aria-hidden="true" />
              Ask Arena Buddy
            </Link>
          </div>
        </section>
      </div>

      {/* Supporting Passes, Schedule & Parking */}
      <div className="grid gap-5 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <TicketCard pass={primaryPass} compact />
          <div className="mt-2 flex justify-end">
            <Link
              to="/tickets"
              className="inline-flex min-h-[44px] items-center gap-1.5 text-sm font-medium text-[#142D25] hover:underline"
            >
              <Ticket className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
              View my passes
            </Link>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-3">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
              <h3 className="font-display text-sm font-bold text-[#18221D]">
                Today&apos;s Schedule
              </h3>
            </div>
            <CountdownBadge
              key={selectedVenue.id}
              label={selectedVenue.countdownLabel}
              offsetMs={selectedVenue.countdownOffsetMs}
            />
            <p className="text-xs text-[#46534D]">{selectedVenue.hoursDisplay}</p>
          </div>
          <Link
            to="/gates"
            className="mt-4 inline-flex min-h-[44px] items-center gap-1 text-sm font-medium text-[#142D25] hover:underline"
          >
            View venue map
            <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-3">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <Bus className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
              <h3 className="font-display text-sm font-bold text-[#18221D]">
                Shuttle &amp; Parking
              </h3>
            </div>
            <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-xs">
              <p className="flex items-center gap-1.5 font-semibold text-[#18221D]">
                <ParkingCircle className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                Saved parking spot
              </p>
              <p className="mt-1 text-[#46534D]">{selectedVenue.visitor.parkingPin}</p>
            </div>
          </div>
          <Link
            to="/shuttle-parking"
            className="mt-4 inline-flex min-h-[44px] items-center gap-1 text-sm font-medium text-[#142D25] hover:underline"
          >
            Manage shuttle &amp; parking
            <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </div>
      </div>

      {/* Pre-Entry Security & Bag-Rule Guide */}
      <SecurityBagGuide venueId={selectedVenue.id} venueName={selectedVenue.name} compact />
    </div>
  );
}
