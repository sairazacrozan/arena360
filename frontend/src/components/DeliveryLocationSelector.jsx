import { MapPin } from 'lucide-react';
import { useVenue } from '../hooks/useVenue';

export default function DeliveryLocationSelector({ compact = false }) {
  const { selectedVenue, selectedLocation, setSelectedLocationId } = useVenue();

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#526059]">
          <MapPin className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
          Delivery Location ({selectedLocation.typeLabel})
        </span>
        {!compact ? (
          <span className="text-[11px] text-[#526059]">
            Supports seats, tables, cabanas, loungers & drop zones
          </span>
        ) : null}
      </div>

      <div className="flex flex-wrap gap-2">
        {selectedVenue.deliveryLocations.map((loc) => {
          const isActive = loc.id === selectedLocation.id;
          return (
            <button
              key={loc.id}
              type="button"
              onClick={() => setSelectedLocationId(loc.id)}
              aria-pressed={isActive}
              className={`rounded-lg border px-3 py-2 text-left text-xs transition-colors cursor-pointer ${
                isActive
                  ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                  : 'border-[#E3E6E1] bg-white text-[#35433D] hover:bg-[#FAFAF7]'
              }`}
            >
              <span className="block text-[10px] font-semibold uppercase tracking-wider text-[#526059]">
                {loc.typeLabel}
              </span>
              <span className="font-semibold text-[#18221D]">{loc.shortLabel}</span>
            </button>
          );
        })}
      </div>

      <p className="text-xs text-[#526059]">
        Active drop-off: <strong className="font-medium text-[#18221D]">{selectedLocation.label}</strong> — {selectedLocation.runnerNote}
      </p>
    </div>
  );
}
