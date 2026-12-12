import { useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CalendarClock,
  Check,
  Info,
  MapPin,
  Minus,
  Plus,
  QrCode,
  RotateCcw,
  Search,
  ShoppingBag,
  Timer,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import DeliveryLocationSelector from '../components/DeliveryLocationSelector';
import OrderTrackingPreview from '../components/OrderTrackingPreview';
import PageHeader from '../components/PageHeader';
import SmartImage from '../components/SmartImage';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';
import { formatCurrency } from '../utils/formatters';

const ORDER_STEPS = [
  { id: 1, title: 'Choose food' },
  { id: 2, title: 'Delivery spot' },
  { id: 3, title: 'Delivery time' },
  { id: 4, title: 'Review & confirm' },
];

export default function FoodDrinksPage() {
  const {
    selectedVenue,
    selectedLocation,
    selectedSchedule,
    setSelectedScheduleId,
    deliveryNote,
    setDeliveryNote,
    cart,
    cartEntries,
    cartTotalCount,
    cartSubtotal,
    updateCartItem,
    clearVenueCart,
  } = useVenue();

  const [activeTab, setActiveTab] = useState('order');
  const [step, setStep] = useState(1);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedVendorId, setSelectedVendorId] = useState('all');
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [showQrScannerNotice, setShowQrScannerNotice] = useState(false);
  const [reviewConfirmed, setReviewConfirmed] = useState(false);
  const [previewSubmitAttempted, setPreviewSubmitAttempted] = useState(false);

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

  const handleConfirmPreview = () => {
    if (!reviewConfirmed || cartTotalCount === 0 || previewSubmitAttempted) return;
    setPreviewSubmitAttempted(true);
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
        <div className="space-y-4">
          <OrderTrackingPreview order={selectedVenue.sampleOrderTracking} />
          <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-sm text-[#46534D]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
            <p>
              Preview mode: This shows how order tracking works. Live kitchen updates aren&apos;t connected in this demo yet.
            </p>
          </div>
        </div>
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
                              : 'bg-white text-[#18221D] border border-[#D8DED9]'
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
            {/* Main Step Content */}
            <div className="space-y-5 lg:col-span-8">
              {step === 1 ? (
                <section aria-label="Step 1: Choose food" className="space-y-4">
                  {/* Search & Filters */}
                  <div className="space-y-3 rounded-xl border border-[#E3E6E1] bg-white p-4">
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

                  {/* Empty state with clear recovery */}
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
                                <p className="text-xs font-medium text-[#46534D]">
                                  {item.vendorName} · {item.category}
                                </p>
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
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-white text-[#142D25] border border-[#E3E6E1]">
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
                        QR camera scanning is turned off in this preview. Please choose your delivery spot manually above.
                      </p>
                    ) : null}
                  </div>

                  <div>
                    <label htmlFor="delivery-note" className="block text-xs font-semibold text-[#18221D]">
                      Optional landmark or delivery note
                    </label>
                    <input
                      id="delivery-note"
                      type="text"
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
                      Get it right away or schedule a break time so you don&apos;t miss anything.
                    </p>
                  </div>

                  <div className="space-y-3" role="radiogroup" aria-label="Delivery timing options">
                    {selectedVenue.scheduleWindows.map((win) => {
                      const isActive = win.id === selectedSchedule.id;
                      return (
                        <button
                          key={win.id}
                          type="button"
                          role="radio"
                          aria-checked={isActive}
                          onClick={() => setSelectedScheduleId(win.id)}
                          className={`flex min-h-[56px] w-full items-center justify-between rounded-xl border p-4 text-left transition-colors cursor-pointer ${
                            isActive
                              ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                              : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D] hover:bg-[#F2F4F0]'
                          }`}
                        >
                          <span className="flex items-center gap-3">
                            <CalendarClock className="h-5 w-5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                            <span>
                              <span className="block text-sm font-bold">{win.label}</span>
                              <span className="block text-xs text-[#46534D]">
                                {win.type === 'immediate'
                                  ? 'Prepared as soon as you order'
                                  : 'Timed to arrive right at your chosen break'}
                              </span>
                            </span>
                          </span>
                          <span
                            className={`flex h-6 w-6 items-center justify-center rounded-full border ${
                              isActive
                                ? 'border-[#142D25] bg-[#142D25] text-[#B9F34D]'
                                : 'border-[#CBD2CC] bg-white'
                            }`}
                          >
                            {isActive ? <Check className="h-3.5 w-3.5" strokeWidth={2.5} aria-hidden="true" /> : null}
                          </span>
                        </button>
                      );
                    })}
                  </div>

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
                      Please check your items, delivery spot, and total price before confirming.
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
                      <ul className="divide-y divide-[#E3E6E1] rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] px-4">
                        {cartEntries.map((entry) => (
                          <li
                            key={entry.id}
                            className="flex items-center justify-between py-3 text-sm"
                          >
                            <div>
                              <p className="font-semibold text-[#18221D]">
                                {entry.qty} × {entry.name}
                              </p>
                              <p className="text-xs text-[#46534D]">{entry.vendorName}</p>
                            </div>
                            <span className="font-semibold text-[#18221D]">
                              {formatCurrency(entry.price * entry.qty)}
                            </span>
                          </li>
                        ))}
                      </ul>

                      <div className="space-y-2 rounded-xl border border-[#E3E6E1] bg-white p-4 text-sm">
                        <div className="flex justify-between text-[#46534D]">
                          <span>Delivery spot</span>
                          <span className="font-semibold text-[#18221D]">
                            {selectedLocation.label}
                          </span>
                        </div>
                        {deliveryNote ? (
                          <div className="flex justify-between text-[#46534D]">
                            <span>Your note</span>
                            <span className="font-medium text-[#18221D]">{deliveryNote}</span>
                          </div>
                        ) : null}
                        <div className="flex justify-between text-[#46534D]">
                          <span>Delivery time</span>
                          <span className="font-semibold text-[#18221D]">
                            {selectedSchedule.label}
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

                      <label className="flex min-h-[44px] items-center gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-sm text-[#18221D] cursor-pointer">
                        <input
                          type="checkbox"
                          checked={reviewConfirmed}
                          onChange={(e) => {
                            setReviewConfirmed(e.target.checked);
                            setPreviewSubmitAttempted(false);
                          }}
                          className="h-5 w-5 accent-[#142D25]"
                        />
                        <span>I confirm my delivery spot and total price ({formatCurrency(cartSubtotal)}).</span>
                      </label>

                      {previewSubmitAttempted ? (
                        <div
                          role="status"
                          className="flex items-start gap-2.5 rounded-xl border border-[#E6D5A7] bg-[#FDF9EC] p-3.5 text-xs text-[#5C4612]"
                        >
                          <Info className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                          <p>
                            <strong>Preview mode:</strong> Live payments and kitchen ordering are not connected yet, so no order was placed. Your tray selections remain saved for this demo.
                          </p>
                        </div>
                      ) : null}
                    </>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E3E6E1] pt-4">
                    <button
                      type="button"
                      onClick={() => setStep(3)}
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-4 py-2 text-sm font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer"
                    >
                      <ArrowLeft className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
                      Back to timing
                    </button>

                    <button
                      type="button"
                      disabled={!reviewConfirmed || cartEntries.length === 0 || previewSubmitAttempted}
                      onClick={handleConfirmPreview}
                      className={`inline-flex min-h-[48px] items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-bold ${
                        !reviewConfirmed || cartEntries.length === 0 || previewSubmitAttempted
                          ? 'border border-[#D8DED9] bg-[#F2F4F0] text-[#5B6862] cursor-not-allowed'
                          : 'bg-[#142D25] text-white hover:bg-[#1C3D32] cursor-pointer'
                      }`}
                    >
                      {previewSubmitAttempted
                        ? 'Preview checked (No order sent)'
                        : `Confirm Order (${formatCurrency(cartSubtotal)})`}
                    </button>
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
                    No items added yet. Pick dishes in Step 1 to see your total.
                  </p>
                ) : (
                  <>
                    <ul className="divide-y divide-[#E3E6E1] text-sm">
                      {cartEntries.map((entry) => (
                        <li
                          key={entry.id}
                          className="flex items-center justify-between py-2.5"
                        >
                          <div className="pr-2">
                            <p className="font-medium text-[#18221D]">
                              {entry.qty} × {entry.name}
                            </p>
                            <p className="text-xs text-[#46534D]">{entry.vendorName}</p>
                          </div>
                          <span className="font-semibold text-[#18221D]">
                            {formatCurrency(entry.price * entry.qty)}
                          </span>
                        </li>
                      ))}
                    </ul>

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
                      {selectedSchedule.label}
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
