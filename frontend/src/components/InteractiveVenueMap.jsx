import { useState } from 'react';
import { Accessibility, CheckCircle2, MapPin } from 'lucide-react';
import StatusPill from './StatusPill';

function getPinColors(status, isSelected) {
  if (isSelected) {
    return { fill: '#142D25', stroke: '#B9F34D', text: '#FFFFFF' };
  }
  if (status === 'Optimal') {
    return { fill: '#B9F34D', stroke: '#142D25', text: '#142D25' };
  }
  if (status === 'Moderate') {
    return { fill: '#FDF9EC', stroke: '#B58B2A', text: '#5C4612' };
  }
  return { fill: '#FDF3F0', stroke: '#B54B34', text: '#7A2A18' };
}

function getTone(status) {
  if (status === 'Optimal') return 'optimal';
  if (status === 'Moderate') return 'moderate';
  return 'attention';
}

export default function InteractiveVenueMap({ venue }) {
  const recommended =
    venue.accessPoints.find((a) => a.id === venue.gateFlow.recommendedEntranceId) ||
    venue.accessPoints[0];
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
          <p className="text-xs text-[#526059]">
            Select any entrance marker to inspect live queue depth, pass eligibility, and accessible routing.
          </p>
        </div>
        <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[11px] font-medium text-[#526059]">
          Schematic Preview
        </span>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-12">
        {/* SVG Interactive Map */}
        <div className="overflow-hidden rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-3 lg:col-span-7">
          <svg
            viewBox="0 0 400 230"
            className="h-auto w-full"
            role="img"
            aria-label={`Interactive entrance schematic for ${venue.name}`}
          >
            {/* Outer perimeter */}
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

            {/* Reusable Venue Zones */}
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

            {/* Entrance Pins */}
            {venue.accessPoints.map((point) => {
              const isSelected = point.id === activePoint.id;
              const colors = getPinColors(point.status, isSelected);
              return (
                <g
                  key={point.id}
                  onClick={() =>
                    setSelectedByVenue((prev) => ({ ...prev, [venue.id]: point.id }))
                  }
                  style={{ cursor: 'pointer' }}
                  role="button"
                  tabIndex={0}
                  aria-label={`${point.name}, ${point.waitMinutes} minutes wait`}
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
                    x={point.mapX - 42}
                    y={point.mapY - 16}
                    width="84"
                    height="32"
                    rx="8"
                    fill={colors.fill}
                    stroke={colors.stroke}
                    strokeWidth={isSelected ? '2.5' : '1.5'}
                  />
                  <text
                    x={point.mapX}
                    y={point.mapY - 2}
                    textAnchor="middle"
                    fontSize="9.5"
                    fontWeight="700"
                    fill={colors.text}
                  >
                    {point.shortName}
                  </text>
                  <text
                    x={point.mapX}
                    y={point.mapY + 10}
                    textAnchor="middle"
                    fontSize="9"
                    fontWeight="600"
                    fill={colors.text}
                  >
                    {point.waitMinutes}m wait
                  </text>
                </g>
              );
            })}
          </svg>

          <div className="mt-2 flex flex-wrap items-center gap-4 px-1 text-[11px] text-[#526059]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#B9F34D] border border-[#142D25]" />
              Optimal
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#FDF9EC] border border-[#B58B2A]" />
              Moderate
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#FDF3F0] border border-[#B54B34]" />
              Busy / High Load
            </span>
          </div>
        </div>

        {/* Selected Entrance Inspector */}
        <div className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4 lg:col-span-5">
          <div className="space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
                  Selected Entrance
                </p>
                <h3 className="mt-0.5 font-display text-base font-bold text-[#18221D]">
                  {activePoint.name}
                </h3>
              </div>
              <StatusPill label={activePoint.status} tone={getTone(activePoint.status)} />
            </div>

            <div className="grid grid-cols-3 gap-2 rounded-lg border border-[#E3E6E1] bg-white p-3 text-center">
              <div>
                <span className="block text-[10px] text-[#526059]">Est. Wait</span>
                <span className="font-display text-base font-bold text-[#142D25]">
                  {activePoint.waitMinutes}m
                </span>
              </div>
              <div>
                <span className="block text-[10px] text-[#526059]">Queue Depth</span>
                <span className="font-display text-base font-bold text-[#18221D]">
                  {activePoint.queueDepth}
                </span>
              </div>
              <div>
                <span className="block text-[10px] text-[#526059]">Flow / Min</span>
                <span className="font-display text-base font-bold text-[#18221D]">
                  {activePoint.throughputPerMin}
                </span>
              </div>
            </div>

            <div className="space-y-2 text-xs text-[#35433D]">
              <p className="flex items-start gap-2">
                <CheckCircle2
                  className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${
                    activePoint.eligible ? 'text-[#142D25]' : 'text-[#7A2A18]'
                  }`}
                  strokeWidth={1.75}
                />
                <span>
                  {activePoint.eligible
                    ? 'Eligible for your active digital pass.'
                    : 'Not recommended for your pass zone.'}
                </span>
              </p>
              <p className="flex items-start gap-2">
                <Accessibility className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#142D25]" strokeWidth={1.75} />
                <span>{activePoint.accessibilityDetail}</span>
              </p>
              <p className="flex items-start gap-2">
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#142D25]" strokeWidth={1.75} />
                <span>{activePoint.openCounters} · {activePoint.detail}</span>
              </p>
            </div>
          </div>

          <p className="mt-4 border-t border-[#E3E6E1] pt-3 text-[11px] text-[#526059]">
            Simulated queue schematic for Milestone 1 UI review.
          </p>
        </div>
      </div>
    </div>
  );
}
