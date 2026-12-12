import { useState } from 'react';
import { CalendarClock, ChefHat, Clock } from 'lucide-react';
import BackendPendingNotice from '../components/BackendPendingNotice';
import StatusPill from '../components/StatusPill';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';

export default function VendorOperationsPage() {
  const { selectedVenue } = useVenue();
  const [vendorFilter, setVendorFilter] = useState('all');

  const orders = selectedVenue.operations.vendorBoard.filter(
    (order) => vendorFilter === 'all' || order.vendorName === vendorFilter
  );

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded bg-[#B9F34D] px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#142D25]">
                <ChefHat className="h-3 w-3" strokeWidth={2} />
                Food Vendor Interface
              </span>
              <span className="rounded border border-[#2B5246] bg-[#19382E] px-2 py-0.5 text-[11px] font-medium text-[#C6D5CE]">
                Kitchen Prep Shell
              </span>
            </div>
            <h1 className="mt-2 font-display text-2xl font-bold tracking-tight sm:text-3xl">
              {selectedVenue.name} — Vendor Kitchen Board
            </h1>
            <p className="mt-1 text-xs text-[#C6D5CE] sm:text-sm">
              Incoming immediate and scheduled SeatServe orders across venue kitchens
            </p>
          </div>
        </div>
      </section>

      <div className="flex flex-col gap-3 rounded-xl border border-[#E3E6E1] bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
        <VenueSelector compact />

        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setVendorFilter('all')}
            className={`rounded-md border px-3 py-1.5 text-xs font-medium cursor-pointer ${
              vendorFilter === 'all'
                ? 'border-[#142D25] bg-[#142D25] text-white'
                : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#526059]'
            }`}
          >
            All Kitchens
          </button>
          {selectedVenue.vendors.map((v) => (
            <button
              key={v.id}
              type="button"
              onClick={() => setVendorFilter(v.name)}
              className={`rounded-md border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                vendorFilter === v.name
                  ? 'border-[#142D25] bg-[#142D25] text-white'
                  : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#526059]'
              }`}
            >
              {v.name}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {orders.map((order) => (
          <article
            key={order.id}
            className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5"
          >
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold text-[#142D25]">
                    {order.id}
                  </span>
                  <h2 className="font-display text-base font-bold text-[#18221D]">
                    {order.vendorName}
                  </h2>
                </div>
                <StatusPill
                  label={order.status}
                  tone={
                    order.status === 'Ready for Runner'
                      ? 'optimal'
                      : order.status === 'Scheduled Hold'
                        ? 'moderate'
                        : 'normal'
                  }
                />
              </div>

              <p className="text-sm font-medium text-[#18221D]">{order.items}</p>

              <div className="space-y-1 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-xs text-[#526059]">
                <p>
                  <strong className="text-[#18221D]">{order.locationType}:</strong>{' '}
                  {order.destinationLabel}
                </p>
                <p className="flex items-center gap-1.5">
                  <CalendarClock className="h-3.5 w-3.5" strokeWidth={1.75} />
                  {order.deliveryMode} ({order.scheduledFor})
                </p>
                <p className="flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5" strokeWidth={1.75} />
                  Ticket age: {order.elapsedMins} mins
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled
              title="Kitchen ticket transitions connect in Milestone 2"
              className="mt-4 w-full rounded-lg border border-[#D8DED9] bg-[#F2F4F0] px-3 py-2 text-xs font-semibold text-[#526059] cursor-not-allowed"
            >
              Mark Ready for Runner (Milestone 2)
            </button>
          </article>
        ))}
      </div>

      <BackendPendingNotice
        title="Kitchen display WebSocket sync pending (Milestone 2)"
        description="Live ticket firing, scheduled-order release timers, and menu stock toggles connect to FastAPI + Redis in Milestone 2."
      />
    </div>
  );
}
