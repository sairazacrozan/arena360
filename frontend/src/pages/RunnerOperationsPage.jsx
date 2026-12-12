import { Bike, Clock, MapPin, Package } from 'lucide-react';
import BackendPendingNotice from '../components/BackendPendingNotice';
import StatusPill from '../components/StatusPill';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';

export default function RunnerOperationsPage() {
  const { selectedVenue } = useVenue();
  const dispatches = selectedVenue.operations.runnerDispatches;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded bg-[#B9F34D] px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#142D25]">
                <Bike className="h-3 w-3" strokeWidth={2} />
                Delivery Runner Interface
              </span>
              <span className="rounded border border-[#2B5246] bg-[#19382E] px-2 py-0.5 text-[11px] font-medium text-[#C6D5CE]">
                Dispatch Queue Shell
              </span>
            </div>
            <h1 className="mt-2 font-display text-2xl font-bold tracking-tight sm:text-3xl">
              {selectedVenue.name} — Runner Dispatch
            </h1>
            <p className="mt-1 text-xs text-[#C6D5CE] sm:text-sm">
              Assigned SeatServe pickups and drop-offs across seats, tables, cabanas, loungers, and drop zones
            </p>
          </div>
        </div>
      </section>

      <div className="rounded-xl border border-[#E3E6E1] bg-white p-4">
        <VenueSelector compact />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {dispatches.map((task) => (
          <article
            key={task.id}
            className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-white p-5"
          >
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold text-[#142D25]">
                    {task.id} · Order {task.orderId}
                  </span>
                  <h2 className="font-display text-base font-bold text-[#18221D]">
                    {task.dropoffLabel}
                  </h2>
                </div>
                <StatusPill
                  label={task.status}
                  tone={task.status === 'Ready for Pickup' ? 'optimal' : 'normal'}
                />
              </div>

              <div className="space-y-1.5 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-xs text-[#526059]">
                <p className="flex items-center gap-1.5">
                  <Package className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
                  Pickup: <strong className="text-[#18221D]">{task.pickupKiosk}</strong> ({task.itemsCount} items)
                </p>
                <p className="flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
                  Location Type: <strong className="text-[#18221D]">{task.locationType}</strong>
                </p>
                <p className="flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
                  Est. walk time: ~{task.walkMinutes} mins
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled
              title="Delivery confirmation connects in Milestone 2"
              className="mt-4 w-full rounded-lg border border-[#D8DED9] bg-[#F2F4F0] px-3 py-2 text-xs font-semibold text-[#526059] cursor-not-allowed"
            >
              Confirm Drop-Off (Milestone 2)
            </button>
          </article>
        ))}
      </div>

      <BackendPendingNotice
        title="Runner dispatch routing pending (Milestone 2)"
        description="Dynamic batch routing, runner claiming, and customer arrival pings connect via FastAPI WebSockets in Milestone 2."
      />
    </div>
  );
}
