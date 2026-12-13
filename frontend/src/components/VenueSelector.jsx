import { useContext } from 'react';
import { Building2, FerrisWheel, Lock, Music, Palmtree, Waves } from 'lucide-react';
import { AuthContext } from '../hooks/authContext';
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
  const auth = useContext(AuthContext);
  const isAuthenticated = Boolean(auth?.isAuthenticated);
  const user = auth?.user || null;

  const isVenueScopedStaff = Boolean(
    isAuthenticated && user?.role && user.role !== 'visitor' && user?.venue_id
  );

  if (isVenueScopedStaff) {
    const assignedVenue =
      venues.find((v) => v.id === user.venue_id) ||
      venues.find((v) => v.id === selectedVenueId) ||
      venues[0];

    if (!assignedVenue) return null;
    const Icon = TYPE_ICONS[assignedVenue.type] || Building2;

    return (
      <div
        className="flex flex-wrap items-center gap-2.5"
        role="region"
        aria-label="Assigned venue"
      >
        <span className="inline-flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-[#526059]">
          <Lock className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
          Assigned venue
        </span>
        <div className="inline-flex min-h-[44px] items-center gap-2 rounded-full border border-[#142D25] bg-[#142D25] px-3.5 py-2 text-xs font-medium text-white sm:text-sm">
          <Icon
            className="h-4 w-4 shrink-0 text-[#B9F34D]"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          <span>{assignedVenue.name}</span>
          {!compact ? (
            <span className="text-xs text-[#C6D5CE]">· {assignedVenue.typeLabel}</span>
          ) : null}
        </div>
      </div>
    );
  }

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
