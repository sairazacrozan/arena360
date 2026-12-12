import { useState } from 'react';
import {
  CalendarClock,
  Minus,
  Plus,
  ShoppingBag,
  Timer,
  UtensilsCrossed,
} from 'lucide-react';
import BackendPendingNotice from '../components/BackendPendingNotice';
import DeliveryLocationSelector from '../components/DeliveryLocationSelector';
import OrderTrackingPreview from '../components/OrderTrackingPreview';
import PageHeader from '../components/PageHeader';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';
import { formatCurrency } from '../utils/formatters';

export default function FoodDrinksPage() {
  const {
    selectedVenue,
    selectedLocation,
    selectedSchedule,
    setSelectedScheduleId,
    cart,
    cartEntries,
    cartTotalCount,
    cartSubtotal,
    updateCartItem,
  } = useVenue();

  const [activeTab, setActiveTab] = useState('order');
  const [selectedVendorId, setSelectedVendorId] = useState('all');
  const [selectedCategory, setSelectedCategory] = useState('All');

  const categories = [
    'All',
    ...Array.from(new Set(selectedVenue.menuItems.map((item) => item.category))),
  ];

  const visibleItems = selectedVenue.menuItems.filter((item) => {
    const matchesVendor =
      selectedVendorId === 'all' || item.vendorId === selectedVendorId;
    const matchesCategory =
      selectedCategory === 'All' || item.category === selectedCategory;
    return matchesVendor && matchesCategory;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="SeatServe — Order & Track"
        subtitle={`Location-based food ordering for ${selectedVenue.name}.`}
        action={
          <div className="inline-flex rounded-lg border border-[#E3E6E1] bg-white p-1">
            <button
              type="button"
              onClick={() => setActiveTab('order')}
              className={`rounded-md px-3 py-1.5 text-xs font-medium cursor-pointer ${
                activeTab === 'order'
                  ? 'bg-[#142D25] text-white'
                  : 'text-[#526059] hover:bg-[#F2F4F0]'
              }`}
            >
              Vendor Menus & Cart
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('track')}
              className={`rounded-md px-3 py-1.5 text-xs font-medium cursor-pointer ${
                activeTab === 'track'
                  ? 'bg-[#142D25] text-white'
                  : 'text-[#526059] hover:bg-[#F2F4F0]'
              }`}
            >
              Order Tracking Preview
            </button>
          </div>
        }
      />

      {/* Venue Switcher + Time Saved Callout */}
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-4 lg:col-span-8">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
            Active Venue
          </p>
          <VenueSelector compact />
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-[#142D25] bg-[#142D25] p-4 text-white lg:col-span-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#1F4237] text-[#B9F34D]">
            <Timer className="h-5 w-5" strokeWidth={1.75} />
          </div>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#B9F34D]">
              Est. Time Saved (Demo)
            </p>
            <p className="font-display text-lg font-bold">
              ~{selectedVenue.timeSaved.minutesSaved} mins saved
            </p>
            <p className="text-[11px] text-[#C6D5CE]">
              {selectedVenue.timeSaved.comparisonNote}
            </p>
          </div>
        </div>
      </div>

      {activeTab === 'track' ? (
        <div className="space-y-4">
          <OrderTrackingPreview order={selectedVenue.sampleOrderTracking} />
          <BackendPendingNotice
            title="Live courier GPS & status stream pending (Milestone 2)"
            description="Order tracking steps above show a static sample workflow. WebSocket runner updates and kitchen timestamps connect in Milestone 2."
          />
        </div>
      ) : (
        <>
          {/* Delivery Location + Schedule Window */}
          <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5">
            <DeliveryLocationSelector />

            <div className="border-t border-[#E3E6E1] pt-4">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#526059]">
                <CalendarClock className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
                Immediate or Scheduled Delivery
              </span>
              <div className="mt-2 flex flex-wrap gap-2">
                {selectedVenue.scheduleWindows.map((win) => {
                  const isActive = win.id === selectedSchedule.id;
                  return (
                    <button
                      key={win.id}
                      type="button"
                      onClick={() => setSelectedScheduleId(win.id)}
                      aria-pressed={isActive}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                        isActive
                          ? 'border-[#142D25] bg-[#142D25] text-white'
                          : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#35433D] hover:bg-[#F2F4F0]'
                      }`}
                    >
                      {win.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </section>

          {/* Vendor + Category Filters */}
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setSelectedVendorId('all')}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                  selectedVendorId === 'all'
                    ? 'border-[#142D25] bg-[#142D25] text-white'
                    : 'border-[#E3E6E1] bg-white text-[#526059] hover:bg-[#F2F4F0]'
                }`}
              >
                All Vendors ({selectedVenue.vendors.length})
              </button>
              {selectedVenue.vendors.map((vendor) => (
                <button
                  key={vendor.id}
                  type="button"
                  onClick={() => setSelectedVendorId(vendor.id)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                    selectedVendorId === vendor.id
                      ? 'border-[#142D25] bg-[#142D25] text-white'
                      : 'border-[#E3E6E1] bg-white text-[#526059] hover:bg-[#F2F4F0]'
                  }`}
                >
                  {vendor.name} · ~{vendor.avgPrepMins}m prep
                </button>
              ))}
            </div>

            <div className="flex flex-wrap gap-2">
              {categories.map((category) => (
                <button
                  key={category}
                  type="button"
                  onClick={() => setSelectedCategory(category)}
                  className={`rounded-md border px-2.5 py-1 text-xs font-medium cursor-pointer ${
                    selectedCategory === category
                      ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                      : 'border-[#E3E6E1] bg-white text-[#526059] hover:bg-[#FAFAF7]'
                  }`}
                >
                  {category}
                </button>
              ))}
            </div>
          </div>

          {/* Menu Items + Cart */}
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-8">
              {visibleItems.map((item) => {
                const qty = cart[item.id] || 0;
                return (
                  <article
                    key={item.id}
                    className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-4"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[11px] font-medium text-[#526059]">
                          {item.category} · {item.dietary}
                        </span>
                        <span className="font-display text-base font-bold text-[#142D25]">
                          {formatCurrency(item.price)}
                        </span>
                      </div>

                      <h2 className="mt-2.5 font-display text-base font-bold text-[#18221D]">
                        {item.name}
                      </h2>
                      <p className="mt-1 text-xs leading-relaxed text-[#526059]">
                        {item.description}
                      </p>
                    </div>

                    <div className="mt-4 flex items-center justify-between border-t border-[#E3E6E1] pt-3">
                      <div className="text-[11px] text-[#526059]">
                        <p className="font-medium text-[#18221D]">{item.vendorName}</p>
                        <p>Est. prep {item.prepTimeMins} mins</p>
                      </div>

                      {qty === 0 ? (
                        <button
                          type="button"
                          onClick={() => updateCartItem(item.id, 1)}
                          className="inline-flex items-center gap-1 rounded-lg bg-[#142D25] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1C3D32] cursor-pointer"
                        >
                          <Plus className="h-3.5 w-3.5" strokeWidth={2} />
                          Add to Cart
                        </button>
                      ) : (
                        <div className="inline-flex items-center gap-2 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-1">
                          <button
                            type="button"
                            aria-label={`Remove one ${item.name}`}
                            onClick={() => updateCartItem(item.id, -1)}
                            className="flex h-6 w-6 items-center justify-center rounded border border-[#E3E6E1] bg-white text-[#18221D] cursor-pointer"
                          >
                            <Minus className="h-3 w-3" strokeWidth={2} />
                          </button>
                          <span className="min-w-[1.25rem] text-center text-xs font-semibold">
                            {qty}
                          </span>
                          <button
                            type="button"
                            aria-label={`Add one ${item.name}`}
                            onClick={() => updateCartItem(item.id, 1)}
                            className="flex h-6 w-6 items-center justify-center rounded bg-[#142D25] text-white cursor-pointer"
                          >
                            <Plus className="h-3 w-3" strokeWidth={2} />
                          </button>
                        </div>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>

            <aside className="lg:col-span-4">
              <div className="sticky top-20 space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5">
                <div className="flex items-center justify-between border-b border-[#E3E6E1] pb-3">
                  <div className="flex items-center gap-2">
                    <ShoppingBag className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
                    <h2 className="font-display text-base font-bold text-[#18221D]">
                      SeatServe Cart
                    </h2>
                  </div>
                  <span className="text-xs font-medium text-[#526059]">
                    {cartTotalCount} items
                  </span>
                </div>

                {cartEntries.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-[#D8DED9] bg-[#FAFAF7] p-4 text-center text-xs text-[#526059]">
                    <UtensilsCrossed
                      className="mx-auto mb-2 h-5 w-5 text-[#526059]"
                      strokeWidth={1.5}
                    />
                    Add items from any vendor to preview delivery to{' '}
                    {selectedLocation.shortLabel}.
                  </div>
                ) : (
                  <ul className="divide-y divide-[#E3E6E1] text-sm">
                    {cartEntries.map((entry) => (
                      <li
                        key={entry.id}
                        className="flex items-center justify-between py-2.5"
                      >
                        <div>
                          <p className="font-medium text-[#18221D]">
                            {entry.qty}x {entry.name}
                          </p>
                          <p className="text-xs text-[#526059]">{entry.vendorName}</p>
                        </div>
                        <span className="font-medium text-[#18221D]">
                          {formatCurrency(entry.price * entry.qty)}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}

                <div className="space-y-2 border-t border-[#E3E6E1] pt-3 text-xs">
                  <div className="flex items-center justify-between text-[#526059]">
                    <span>Drop-off ({selectedLocation.typeLabel})</span>
                    <span className="font-medium text-[#18221D]">
                      {selectedLocation.shortLabel}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[#526059]">
                    <span>Delivery Window</span>
                    <span className="font-medium text-[#18221D]">
                      {selectedSchedule.label}
                    </span>
                  </div>
                  <div className="flex items-center justify-between pt-1 text-base font-bold text-[#18221D]">
                    <span>Estimated Total</span>
                    <span>{formatCurrency(cartSubtotal)}</span>
                  </div>
                </div>

                <button
                  type="button"
                  disabled
                  title="Order checkout connects in Milestone 2"
                  className="w-full rounded-lg border border-[#D8DED9] bg-[#F2F4F0] px-4 py-2.5 text-xs font-semibold text-[#526059] cursor-not-allowed"
                >
                  Place Order Disabled (Milestone 2)
                </button>

                <BackendPendingNotice
                  title="Local cart preview only"
                  description="Payments, kitchen dispatch, and live runner assignment require Milestone 2 backend APIs."
                />
              </div>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
