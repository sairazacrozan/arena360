import { useState } from 'react';
import { Accessibility, CheckCircle2, MapPin } from 'lucide-react';
import {
  getFriendlyQueueLabel,
  getQueueTone,
  getRecommendedEntrance,
} from '../utils/formatters';
import StatusPill from './StatusPill';

function getPinColors(status, isSelected, isStale = false) {
  if (isSelected) {
    return { fill: '#142D25', stroke: '#B9F34D', text: '#FFFFFF' };
  }
  if (isStale) {
    return { fill: '#FDF9EC', stroke: '#B58B2A', text: '#5C4612' };
  }
  if (status === 'Optimal') {
    return { fill: '#B9F34D', stroke: '#142D25', text: '#142D25' };
  }
  if (status === 'Moderate') {
    return { fill: '#FDF9EC', stroke: '#B58B2A', text: '#5C4612' };
  }
  if (status === 'Closed' || status === 'Restricted') {
    return { fill: '#F2F4F0', stroke: '#6A7570', text: '#35433D' };
  }
  return { fill: '#FDF3F0', stroke: '#B54B34', text: '#7A2A18' };
}

export default function InteractiveVenueMap({ venue, savedParkingPin = null }) {
  const recommended = getRecommendedEntrance(venue);
  const [selectedByVenue, setSelectedByVenue] = useState({});
  const selectedId = selectedByVenue[venue.id] || recommended.id;
  const activePoint =
    venue.accessPoints.find((a) => a.id === selectedId) || recommended;

  return (
    <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-base font-bold text-[#18221D]">
            Interactive Venue Map · {venue.name}
          </h2>
          <p className="text-xs text-[#46534D]">
            Tap any entrance on the map to see wait time, directions, and step-free access.
          </p>
        </div>
        <span className="rounded-full border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-1 text-xs font-medium text-[#46534D]">
          Sample Map
        </span>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-12">
        <div className="overflow-hidden rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-3 lg:col-span-7">
          <svg
            viewBox="0 0 400 230"
            className="h-auto w-full"
            role="img"
            aria-label={`Interactive entrance map for ${venue.name}`}
          >
            <rect
              x="25"
              y="18"
              width="350"
              height="194"
              rx="18"
              fill="#FFFFFF"
              stroke="#D5DDD7"
              strokeWidth="1.5"
            />

            {venue.gateFlow.mapZones.map((zone) => (
              <g key={zone.id}>
                <rect
                  x={zone.x}
                  y={zone.y}
                  width={zone.w}
                  height={zone.h}
                  rx="10"
                  fill="#F2F4F0"
                  stroke="#D8DED9"
                  strokeWidth="1"
                />
                <text
                  x={zone.x + zone.w / 2}
                  y={zone.y + zone.h / 2 + 4}
                  textAnchor="middle"
                  fontSize="11"
                  fontWeight="600"
                  fill="#35433D"
                >
                  {zone.label}
                </text>
              </g>
            ))}

            {venue.accessPoints.map((point) => {
              const isSelected = point.id === activePoint.id;
              const isStale = Boolean(point.isStale);
              const colors = getPinColors(point.status, isSelected, isStale);
              const statusLabel = isStale
                ? 'Stale Telemetry'
                : point.friendlyLabel || getFriendlyQueueLabel(point.status);
              const pinSubtext = point.closed
                ? 'Closed'
                : isStale
                  ? 'Stale data'
                  : `${point.waitMinutes}m wait`;
              return (
                <g
                  key={point.id}
                  onClick={() =>
                    setSelectedByVenue((prev) => ({ ...prev, [venue.id]: point.id }))
                  }
                  style={{ cursor: 'pointer' }}
                  role="button"
                  tabIndex={0}
                  aria-label={`${point.name}, ${statusLabel}, ${point.closed ? 'temporarily unavailable' : isStale ? 'outdated telemetry' : `${point.waitMinutes} minutes wait`}`}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      setSelectedByVenue((prev) => ({
                        ...prev,
                        [venue.id]: point.id,
                      }));
                    }
                  }}
                >
                  <rect
                    x={point.mapX - 44}
                    y={point.mapY - 18}
                    width="88"
                    height="36"
                    rx="8"
                    fill={colors.fill}
                    stroke={colors.stroke}
                    strokeWidth={isSelected ? '2.5' : '1.5'}
                  />
                  <text
                    x={point.mapX}
                    y={point.mapY - 2}
                    textAnchor="middle"
                    fontSize="10"
                    fontWeight="700"
                    fill={colors.text}
                  >
                    {point.shortName}
                  </text>
                  <text
                    x={point.mapX}
                    y={point.mapY + 11}
                    textAnchor="middle"
                    fontSize="9.5"
                    fontWeight="600"
                    fill={colors.text}
                  >
                    {pinSubtext}
                  </text>
                </g>
              );
            })}
          </svg>

          <div className="mt-2 flex flex-wrap items-center gap-4 px-1 text-xs text-[#46534D]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-sm border border-[#142D25] bg-[#B9F34D]" aria-hidden="true" />
              Short Queue
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-sm border border-[#B58B2A] bg-[#FDF9EC]" aria-hidden="true" />
              Moderate / Stale
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-sm border border-[#B54B34] bg-[#FDF3F0]" aria-hidden="true" />
              Very Busy
            </span>
          </div>
        </div>

        {/* Accessible Text Entrance Selector + Inspector */}
        <div className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4 lg:col-span-5">
          <div className="space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-xs font-semibold text-[#46534D]">Selected Entrance</p>
                <h3 className="mt-0.5 font-display text-base font-bold text-[#18221D]">
                  {activePoint.name}
                </h3>
              </div>
              <StatusPill
                label={
                  activePoint.isStale
                    ? 'Stale Telemetry'
                    : activePoint.friendlyLabel || getFriendlyQueueLabel(activePoint.status)
                }
                tone={activePoint.isStale ? 'moderate' : getQueueTone(activePoint.status)}
              />
            </div>

            <div className="grid grid-cols-2 gap-3 rounded-lg border border-[#E3E6E1] bg-white p-3">
              <div>
                <span className="block text-xs text-[#46534D]">Est. Wait Time</span>
                <span className="font-display text-lg font-bold text-[#142D25]">
                  {activePoint.closed
                    ? 'Closed'
                    : activePoint.isStale
                      ? `Stale (${activePoint.waitMinutes}m old)`
                      : `${activePoint.waitMinutes} mins`}
                </span>
              </div>
              <div>
                <span className="block text-xs text-[#46534D]">Open Lanes</span>
                <span className="font-display text-sm font-bold text-[#18221D]">
                  {activePoint.openCounters}
                </span>
              </div>
            </div>

            <div className="space-y-2 text-xs text-[#35433D]">
              <p className="flex items-start gap-2">
                <CheckCircle2
                  className={`mt-0.5 h-4 w-4 shrink-0 ${
                    activePoint.isStale
                      ? 'text-[#7A2A18]'
                      : activePoint.eligible && !activePoint.closed && !activePoint.restricted
                        ? 'text-[#142D25]'
                        : 'text-[#7A2A18]'
                  }`}
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <span>
                  {activePoint.isStale
                    ? 'Telemetry is outdated (>15 mins) — excluded from active recommendations.'
                    : activePoint.closed || activePoint.restricted
                      ? 'Unavailable for regular guest entry.'
                      : activePoint.eligible
                        ? 'Your pass works at this entrance.'
                        : 'Best for other ticket zones.'}
                </span>
              </p>
              <p className="flex items-start gap-2">
                <Accessibility className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                <span>{activePoint.accessibilityDetail}</span>
              </p>
              <p className="flex items-start gap-2">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                <span>{activePoint.detail}</span>
              </p>
            </div>
          </div>

          <p className="mt-4 border-t border-[#E3E6E1] pt-3 text-xs text-[#46534D]">
            Sample venue layout — tap any entrance above or in the list below.
          </p>
          {savedParkingPin ? (
            <div className="mt-2 rounded-lg border border-[#C9DEC3] bg-[#F1FCE0] px-3 py-2 text-xs text-[#142D25]">
              <p className="font-semibold">
                Saved Car Pin: {savedParkingPin.area_label}
              </p>
              <p className="mt-0.5 text-[11px] text-[#35433D]">
                {[savedParkingPin.floor_level, savedParkingPin.zone_label, savedParkingPin.slot_number]
                  .filter(Boolean)
                  .join(' · ') || 'Personal manual location pin'}
                {savedParkingPin.maps_url ? ' · GPS directions saved' : ''}
              </p>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
