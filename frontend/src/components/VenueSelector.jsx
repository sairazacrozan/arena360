import { Building2, FerrisWheel, Music, Palmtree, Waves } from 'lucide-react';
import { useVenue } from '../hooks/useVenue';

const TYPE_ICONS = {
  stadium: Building2,
  waterpark: Waves,
  amusement_park: FerrisWheel,
  resort: Palmtree,
  event_venue: Music,
};

export default function VenueSelector({ compact = false }) {
  const { venues, selectedVenueId, setSelectedVenueId } = useVenue();

  return (
    <div
      className={compact ? 'flex flex-wrap items-center gap-1.5' : 'flex flex-wrap items-center gap-2'}
      role="group"
      aria-label="Select venue demonstration profile"
    >
      {venues.map((venue) => {
        const Icon = TYPE_ICONS[venue.type] || Building2;
        const active = venue.id === selectedVenueId;
        return (
          <button
            key={venue.id}
            type="button"
            onClick={() => setSelectedVenueId(venue.id)}
            aria-pressed={active}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
              active
                ? 'border-[#142D25] bg-[#142D25] text-white'
                : 'border-[#E3E6E1] bg-white text-[#35433D] hover:bg-[#F2F4F0]'
            }`}
          >
            <Icon
              className={`h-3.5 w-3.5 ${active ? 'text-[#B9F34D]' : 'text-[#526059]'}`}
              strokeWidth={1.75}
            />
            <span>{venue.name}</span>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] ${
                active
                  ? 'bg-[#1F4237] text-[#B9F34D]'
                  : 'bg-[#F2F4F0] text-[#526059]'
              }`}
            >
              {venue.typeLabel}
            </span>
          </button>
        );
      })}
    </div>
  );
}
