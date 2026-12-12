import { MapPin } from 'lucide-react';
import { useVenue } from '../hooks/useVenue';

export default function DeliveryLocationSelector({ compact = false }) {
  const { selectedVenue, selectedLocation, setSelectedLocationId } = useVenue();

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#18221D]">
          <MapPin className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
          Delivery spot ({selectedLocation.typeLabel})
        </span>
        {!compact ? (
          <span className="text-xs text-[#46534D]">
            Seats, tables, cabanas, loungers &amp; pickup zones
          </span>
        ) : null}
      </div>

      <div className="flex flex-wrap gap-2" role="group" aria-label="Select delivery spot">
        {selectedVenue.deliveryLocations.map((loc) => {
          const isActive = loc.id === selectedLocation.id;
          return (
            <button
              key={loc.id}
              type="button"
              onClick={() => setSelectedLocationId(loc.id)}
              aria-pressed={isActive}
              className={`min-h-[44px] rounded-lg border px-3.5 py-2 text-left text-xs transition-colors cursor-pointer ${
                isActive
                  ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                  : 'border-[#E3E6E1] bg-white text-[#18221D] hover:bg-[#FAFAF7]'
              }`}
            >
              <span className="block text-[11px] font-semibold uppercase tracking-wide text-[#46534D]">
                {loc.typeLabel}
              </span>
              <span className="text-xs font-semibold text-[#18221D] sm:text-sm">
                {loc.shortLabel}
              </span>
            </button>
          );
        })}
      </div>

      <p className="text-xs text-[#46534D]">
        Delivering to:{' '}
        <strong className="font-semibold text-[#18221D]">{selectedLocation.label}</strong>
      </p>
    </div>
  );
}
