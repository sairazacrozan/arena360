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
      className="flex flex-wrap items-center gap-2"
      role="group"
      aria-label="Choose a venue"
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
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-full border px-3.5 py-2 text-xs font-medium transition-colors cursor-pointer sm:text-sm ${
              active
                ? 'border-[#142D25] bg-[#142D25] text-white'
                : 'border-[#E3E6E1] bg-white text-[#18221D] hover:bg-[#F2F4F0]'
            }`}
          >
            <Icon
              className={`h-4 w-4 shrink-0 ${active ? 'text-[#B9F34D]' : 'text-[#46534D]'}`}
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <span>{venue.name}</span>
            {!compact ? (
              <span
                className={`text-xs ${
                  active ? 'text-[#C6D5CE]' : 'text-[#46534D]'
                }`}
              >
                · {venue.typeLabel}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
