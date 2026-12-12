import {
  Accessibility,
  ArrowRight,
  Bus,
  CalendarClock,
  Compass,
  DoorOpen,
  MessageSquare,
  ParkingCircle,
  Plus,
  ShoppingBag,
  Sparkles,
  Ticket,
  Timer,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import CountdownBadge from '../components/CountdownBadge';
import DeliveryLocationSelector from '../components/DeliveryLocationSelector';
import OrderTrackingPreview from '../components/OrderTrackingPreview';
import StatusPill from '../components/StatusPill';
import TicketCard from '../components/TicketCard';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';
import { formatCurrency } from '../utils/formatters';

export default function FanHomePage() {
  const {
    selectedVenue,
    selectedLocation,
    selectedSchedule,
    setSelectedScheduleId,
    cart,
    cartTotalCount,
    updateCartItem,
  } = useVenue();

  const recommendedEntrance =
    selectedVenue.accessPoints.find(
      (a) => a.id === selectedVenue.gateFlow.recommendedEntranceId
    ) || selectedVenue.accessPoints[0];
  const accessibleEntrance =
    selectedVenue.accessPoints.find(
      (a) => a.id === selectedVenue.gateFlow.accessibleEntranceId
    ) || recommendedEntrance;
  const primaryPass = selectedVenue.passes[0];
  const featuredItems = selectedVenue.menuItems.slice(0, 3);
  const totalEstimatedMinutesSaved =
    selectedVenue.timeSaved.minutesSaved + selectedVenue.gateFlow.timeSavedMins;

  return (
    <div className="space-y-6">
      {/* Header + Two Equally Prominent Primary Actions */}
      <section
        aria-label="Welcome and primary actions"
        className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6"
      >
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-[#B9F34D] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#142D25]">
                {selectedVenue.typeLabel} · {selectedVenue.name}
              </span>
              <span className="text-xs text-[#C6D5CE]">
                Welcome, {selectedVenue.visitor.name}
              </span>
            </div>
            <h1 className="font-display text-2xl font-extrabold tracking-tight sm:text-3xl">
              Spend less time in queues and more time enjoying your day.
            </h1>
            <p className="max-w-2xl text-sm text-[#DCE6E1]">
              {selectedVenue.eventTitle} · {selectedVenue.hoursDisplay}. Order straight to your{' '}
              {selectedLocation.typeLabel.toLowerCase()} with <strong className="text-white">SeatServe</strong> or enter through the fastest lane with <strong className="text-white">GateFlow</strong>.
            </p>
          </div>

          <div className="flex flex-col gap-2.5 sm:flex-row lg:shrink-0">
            <Link
              to="/food"
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#B9F34D] px-5 py-3 text-sm font-bold text-[#142D25] hover:brightness-95"
            >
              <ShoppingBag className="h-4 w-4" strokeWidth={2} />
              Order food{cartTotalCount > 0 ? ` (${cartTotalCount})` : ''}
            </Link>
            <Link
              to="/gates"
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-[#3B6658] bg-[#1D3F34] px-5 py-3 text-sm font-bold text-white hover:bg-[#244D40]"
            >
              <DoorOpen className="h-4 w-4 text-[#B9F34D]" strokeWidth={2} />
              Find the quickest entrance
            </Link>
          </div>
        </div>

        {/* Combined Estimated Time Saved Bar */}
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#25473C] bg-[#19382E] px-4 py-2.5 text-xs">
          <span className="inline-flex items-center gap-2 text-[#DCE6E1]">
            <Timer className="h-4 w-4 text-[#B9F34D]" strokeWidth={1.75} />
            Estimated combined queue time saved today:{' '}
            <strong className="font-semibold text-white">
              ~{totalEstimatedMinutesSaved} mins
            </strong>{' '}
            ({selectedVenue.timeSaved.minutesSaved}m SeatServe +{' '}
            {selectedVenue.gateFlow.timeSavedMins}m GateFlow)
          </span>
          <span className="rounded bg-[#142D25] px-2 py-0.5 text-[10px] font-medium text-[#B9F34D]">
            Simulated Demo Estimate
          </span>
        </div>
      </section>

      {/* Reusable Multi-Venue Selector */}
      <div className="rounded-xl border border-[#E3E6E1] bg-white p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
            Select Venue Type & Profile (Demo)
          </span>
          <span className="text-[11px] text-[#526059]">
            Stadium · Water Park · Amusement Park · Resort · Event Venue
          </span>
        </div>
        <VenueSelector />
      </div>

      {/* Twin Product Pillars: SeatServe & GateFlow */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Pillar 1: SeatServe */}
        <section
          aria-label="SeatServe pillar"
          className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5"
        >
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#142D25]">
                  Pillar 1 · SeatServe
                </span>
                <h2 className="mt-0.5 font-display text-xl font-bold text-[#18221D]">
                  Location-Based Food Delivery
                </h2>
              </div>
              <span className="rounded-md border border-[#B9F34D] bg-[#F1FCE0] px-2.5 py-1 text-xs font-semibold text-[#142D25]">
                ~{selectedVenue.timeSaved.minutesSaved}m saved (Demo)
              </span>
            </div>

            <DeliveryLocationSelector compact />

            <div className="space-y-1.5 border-t border-[#E3E6E1] pt-3">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
                <CalendarClock className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
                Delivery Timing
              </span>
              <div className="flex flex-wrap gap-1.5">
                {selectedVenue.scheduleWindows.map((win) => {
                  const isActive = win.id === selectedSchedule.id;
                  return (
                    <button
                      key={win.id}
                      type="button"
                      onClick={() => setSelectedScheduleId(win.id)}
                      aria-pressed={isActive}
                      className={`rounded-md border px-2.5 py-1 text-xs font-medium cursor-pointer ${
                        isActive
                          ? 'border-[#142D25] bg-[#142D25] text-white'
                          : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#35433D]'
                      }`}
                    >
                      {win.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="mt-5 flex items-center justify-between border-t border-[#E3E6E1] pt-4">
            <span className="text-xs text-[#526059]">
              {selectedVenue.vendors.length} kitchens open
            </span>
            <Link
              to="/food"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32]"
            >
              Order food
              <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
            </Link>
          </div>
        </section>

        {/* Pillar 2: GateFlow */}
        <section
          aria-label="GateFlow pillar"
          className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5"
        >
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#142D25]">
                  Pillar 2 · GateFlow
                </span>
                <h2 className="mt-0.5 font-display text-xl font-bold text-[#18221D]">
                  Smart Entry & Queue Control
                </h2>
              </div>
              <span className="rounded-md border border-[#B9F34D] bg-[#F1FCE0] px-2.5 py-1 text-xs font-semibold text-[#142D25]">
                ~{selectedVenue.gateFlow.timeSavedMins}m saved (Demo)
              </span>
            </div>

            <div className="rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-[11px] font-medium text-[#526059]">
                    Recommended Eligible Entrance
                  </span>
                  <h3 className="font-display text-base font-bold text-[#18221D]">
                    {recommendedEntrance.name}
                  </h3>
                </div>
                <StatusPill label={recommendedEntrance.status} tone="optimal" />
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2 rounded-lg border border-[#E3E6E1] bg-white p-2.5 text-center">
                <div>
                  <span className="block text-[10px] text-[#526059]">Est. Wait</span>
                  <span className="font-display text-base font-bold text-[#142D25]">
                    {recommendedEntrance.waitMinutes}m
                  </span>
                </div>
                <div>
                  <span className="block text-[10px] text-[#526059]">Counters</span>
                  <span className="font-display text-xs font-bold text-[#18221D]">
                    {recommendedEntrance.openCounters}
                  </span>
                </div>
                <div>
                  <span className="block text-[10px] text-[#526059]">Pass Check</span>
                  <span className="font-display text-xs font-bold text-[#142D25]">
                    Eligible
                  </span>
                </div>
              </div>
            </div>

            <div className="space-y-1.5 text-xs text-[#526059]">
              <p className="flex items-start gap-1.5">
                <Accessibility className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#142D25]" strokeWidth={1.75} />
                <span>
                  <strong className="text-[#18221D]">Accessible option:</strong>{' '}
                  {accessibleEntrance.name} ({accessibleEntrance.waitMinutes}m wait)
                </span>
              </p>
              <p>{selectedVenue.gateFlow.redistributionNotice}</p>
            </div>
          </div>

          <div className="mt-5 flex items-center justify-between border-t border-[#E3E6E1] pt-4">
            <span className="text-xs text-[#526059]">
              {selectedVenue.accessPoints.length} monitored entrances
            </span>
            <Link
              to="/gates"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32]"
            >
              Find the quickest entrance
              <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
            </Link>
          </div>
        </section>
      </div>

      {/* Quick Food Picks + Order Tracking Preview */}
      <section aria-label="Popular food picks" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-bold text-[#18221D]">
            Popular Menu Picks at {selectedVenue.name}
          </h2>
          <Link
            to="/food"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#142D25] hover:underline"
          >
            All menus & cart
            <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
          </Link>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {featuredItems.map((item) => {
            const qty = cart[item.id] || 0;
            return (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-4"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[11px] font-medium text-[#526059]">
                      {item.vendorName}
                    </span>
                    <span className="font-display text-base font-bold text-[#142D25]">
                      {formatCurrency(item.price)}
                    </span>
                  </div>
                  <h3 className="mt-2 font-display text-base font-bold text-[#18221D]">
                    {item.name}
                  </h3>
                  <p className="mt-1 text-xs text-[#526059]">{item.description}</p>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-[#E3E6E1] pt-3">
                  <span className="text-[11px] text-[#526059]">
                    Prep ~{item.prepTimeMins}m · {item.dietary}
                  </span>
                  <button
                    type="button"
                    onClick={() => updateCartItem(item.id, 1)}
                    className="inline-flex items-center gap-1 rounded-lg bg-[#142D25] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1C3D32] cursor-pointer"
                  >
                    <Plus className="h-3.5 w-3.5" strokeWidth={2} />
                    {qty > 0 ? `In Cart (${qty})` : 'Add'}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {/* Tracking + Arena Buddy */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <OrderTrackingPreview order={selectedVenue.sampleOrderTracking} />
        </div>

        <section className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-[#F2F4F0] p-5 lg:col-span-5">
          <div className="space-y-2.5">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
                <Sparkles className="h-5 w-5" strokeWidth={1.75} />
              </div>
              <div>
                <h2 className="font-display text-base font-bold text-[#18221D]">
                  Arena Buddy · Personal Assistant
                </h2>
                <p className="text-xs text-[#526059]">
                  Food, quickest entrances, activities & transit
                </p>
              </div>
            </div>
            <p className="text-xs leading-relaxed text-[#35433D]">
              Ask Arena Buddy for a step-free entrance, schedule SeatServe delivery, or check return shuttles.
            </p>
          </div>

          <div className="mt-4 flex items-center justify-between border-t border-[#D8DED9] pt-4">
            <span className="text-[11px] text-[#526059]">UI Preview</span>
            <Link
              to="/buddy"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32]"
            >
              <MessageSquare className="h-3.5 w-3.5 text-[#B9F34D]" strokeWidth={1.75} />
              Open Arena Buddy
            </Link>
          </div>
        </section>
      </div>

      {/* Supporting Pass, Countdown & Transit */}
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <TicketCard pass={primaryPass} compact />
          <div className="mt-2 flex justify-end">
            <Link
              to="/tickets"
              className="inline-flex items-center gap-1 text-xs font-medium text-[#142D25] hover:underline"
            >
              <Ticket className="h-3.5 w-3.5" strokeWidth={1.75} />
              Open {selectedVenue.terminology.passesNavLabel}
            </Link>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-3">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h3 className="font-display text-sm font-bold text-[#18221D]">
                Schedule & Map
              </h3>
            </div>
            <CountdownBadge
              key={selectedVenue.id}
              label={selectedVenue.countdownLabel}
              offsetMs={selectedVenue.countdownOffsetMs}
            />
            <p className="text-xs text-[#526059]">{selectedVenue.hoursDisplay}</p>
          </div>
          <Link
            to="/gates"
            className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-[#142D25] hover:underline"
          >
            Open interactive map
            <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
          </Link>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-3">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <Bus className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h3 className="font-display text-sm font-bold text-[#18221D]">
                Shuttle & Parking
              </h3>
            </div>
            <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-xs">
              <p className="flex items-center gap-1.5 font-semibold text-[#18221D]">
                <ParkingCircle className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
                Vehicle Pin (Demo)
              </p>
              <p className="mt-1 text-[#526059]">{selectedVenue.visitor.parkingPin}</p>
            </div>
          </div>
          <Link
            to="/shuttle-parking"
            className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-[#142D25] hover:underline"
          >
            View shuttle & parking
            <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
          </Link>
        </div>
      </div>
    </div>
  );
}
