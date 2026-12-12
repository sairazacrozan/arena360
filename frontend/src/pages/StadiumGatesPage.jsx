import { useState } from 'react';
import {
  Accessibility,
  ArrowLeftRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  DoorOpen,
  Info,
  MapPin,
  RotateCcw,
  Timer,
  TrendingUp,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import InteractiveVenueMap from '../components/InteractiveVenueMap';
import PageHeader from '../components/PageHeader';
import StatusPill from '../components/StatusPill';
import TicketValidationCard from '../components/TicketValidationCard';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';
import {
  getAccessibleEntrance,
  getFriendlyQueueLabel,
  getQueueTone,
  getRecommendedEntrance,
} from '../utils/formatters';

export default function StadiumGatesPage() {
  const { selectedVenue } = useVenue();
  const [filter, setFilter] = useState('all');
  const [showAdvancedForecast, setShowAdvancedForecast] = useState(false);

  const recommended = getRecommendedEntrance(selectedVenue);
  const accessible = getAccessibleEntrance(selectedVenue);

  const visiblePoints = selectedVenue.accessPoints.filter((point) => {
    const isUsable = !point.closed && !point.restricted && point.status !== 'Closed';
    if (filter === 'eligible') return point.eligible && isUsable;
    if (filter === 'accessible') return point.accessible && isUsable;
    if (filter === 'fast') return point.waitMinutes <= 10 && isUsable;
    return true;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={selectedVenue.terminology.accessTitle}
        subtitle={selectedVenue.terminology.accessSubtitle}
      />

      <VenueSelector compact />

      {/* Smart Eligible Entrance Recommendation */}
      <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2">
            <span className="inline-block rounded-full bg-[#B9F34D] px-3 py-0.5 text-xs font-bold text-[#142D25]">
              Best entrance for your pass
            </span>
            <h2 className="font-display text-2xl font-extrabold tracking-tight">
              Use {recommended.name} ({recommended.waitMinutes} min wait)
            </h2>
            <p className="inline-flex items-center gap-1.5 text-sm text-[#DCE6E1]">
              <MapPin className="h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={1.75} aria-hidden="true" />
              <span>{recommended.detail} · {recommended.openCounters}</span>
            </p>
          </div>

          <div className="shrink-0 rounded-xl border border-[#25473C] bg-[#19382E] p-4 sm:min-w-[230px]">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#B9F34D]">
              <Timer className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
              Est. Time Saved (Sample)
            </span>
            <p className="mt-1 font-display text-3xl font-extrabold text-white">
              ~{selectedVenue.gateFlow.timeSavedMins} mins
            </p>
            <p className="mt-1 text-xs text-[#C6D5CE]">
              {selectedVenue.gateFlow.timeSavedNote}
            </p>
          </div>
        </div>

        <div className="mt-5 grid gap-3 md:grid-cols-2">
          <div className="flex items-start gap-2.5 rounded-lg border border-[#25473C] bg-[#19382E] p-3.5 text-xs text-[#DCE6E1]">
            <ArrowLeftRight className="mt-0.5 h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={1.75} aria-hidden="true" />
            <div>
              <p className="font-semibold text-white">Helpful Crowd Tip</p>
              <p className="mt-0.5 leading-relaxed">{selectedVenue.gateFlow.redistributionNotice}</p>
            </div>
          </div>
          <div className="flex items-start gap-2.5 rounded-lg border border-[#25473C] bg-[#19382E] p-3.5 text-xs text-[#DCE6E1]">
            <Accessibility className="mt-0.5 h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={1.75} aria-hidden="true" />
            <div>
              <p className="font-semibold text-white">
                Step-Free Entrance: {accessible.name} ({accessible.waitMinutes}m)
              </p>
              <p className="mt-0.5 leading-relaxed">{accessible.accessibilityDetail}</p>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Venue Map */}
      <InteractiveVenueMap venue={selectedVenue} />

      {/* Entrance List with Plain-Language Labels */}
      <section className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-display text-lg font-bold text-[#18221D]">
              All Entrances (Sample Wait Times)
            </h2>
            <p className="text-sm text-[#46534D]">
              Only open, eligible entrances are recommended for your pass.
            </p>
          </div>

          <div className="flex flex-wrap gap-1.5 rounded-lg border border-[#E3E6E1] bg-white p-1" role="group" aria-label="Filter entrances">
            {[
              { id: 'all', label: 'All' },
              { id: 'eligible', label: 'For my pass' },
              { id: 'accessible', label: 'Step-free' },
              { id: 'fast', label: 'Short wait' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilter(tab.id)}
                aria-pressed={filter === tab.id}
                className={`min-h-[44px] rounded-md px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer ${
                  filter === tab.id
                    ? 'bg-[#142D25] text-white'
                    : 'text-[#46534D] hover:bg-[#F2F4F0]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {visiblePoints.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#CBD2CC] bg-white p-8 text-center">
            <p className="font-display text-base font-bold text-[#18221D]">
              No entrances match this filter
            </p>
            <p className="mt-1 text-sm text-[#46534D]">
              Show all entrances to compare wait times and directions.
            </p>
            <button
              type="button"
              onClick={() => setFilter('all')}
              className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              <RotateCcw className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
              Show all entrances
            </button>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {visiblePoints.map((point) => {
              const isRecommended = point.id === recommended.id;
              const isUnavailable = Boolean(point.closed || point.restricted);
              return (
                <article
                  key={point.id}
                  className={`rounded-xl border bg-white p-5 ${
                    isRecommended
                      ? 'border-[#142D25] ring-1 ring-[#142D25]/10'
                      : 'border-[#E3E6E1]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div
                        className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-lg ${
                          isRecommended
                            ? 'bg-[#142D25] text-[#B9F34D]'
                            : 'bg-[#F2F4F0] text-[#142D25]'
                        }`}
                      >
                        <DoorOpen className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="font-display text-base font-bold text-[#18221D]">
                            {point.name}
                          </h3>
                          {isRecommended ? (
                            <span className="rounded-full bg-[#B9F34D] px-2.5 py-0.5 text-xs font-bold text-[#142D25]">
                              Recommended
                            </span>
                          ) : null}
                        </div>
                        <p className="text-xs text-[#46534D]">{point.zone}</p>
                      </div>
                    </div>
                    <StatusPill
                      label={getFriendlyQueueLabel(point.status)}
                      tone={getQueueTone(point.status)}
                    />
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3">
                    <div>
                      <span className="flex items-center gap-1 text-xs text-[#46534D]">
                        <Clock className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                        Estimated Wait
                      </span>
                      <span className="font-display text-lg font-bold text-[#142D25]">
                        {isUnavailable ? 'Unavailable' : `${point.waitMinutes} mins`}
                      </span>
                    </div>
                    <div>
                      <span className="block text-xs text-[#46534D]">Open Lanes</span>
                      <span className="font-display text-sm font-bold text-[#18221D]">
                        {point.openCounters}
                      </span>
                    </div>
                  </div>

                  <div className="mt-3 space-y-1.5 text-xs text-[#46534D]">
                    <p className="flex items-center gap-1.5">
                      <CheckCircle2
                        className={`h-4 w-4 shrink-0 ${
                          point.eligible && !isUnavailable ? 'text-[#142D25]' : 'text-[#7A2A18]'
                        }`}
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      <span>
                        {isUnavailable
                          ? 'Closed or restricted — not recommended'
                          : point.eligible
                            ? 'Works with your pass'
                            : 'For other ticket sections'}
                      </span>
                    </p>
                    <p className="flex items-center gap-1.5">
                      <Accessibility className="h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                      <span>{point.accessibilityDetail}</span>
                    </p>
                    <p className="flex items-center gap-1.5">
                      <MapPin className="h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                      <span>{point.detail}</span>
                    </p>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* Digital Pass Verification */}
      <TicketValidationCard
        validation={selectedVenue.gateFlow.ticketValidation}
        venueName={selectedVenue.name}
      />

      {/* Expandable Queue Outlook & Detailed Analytics (Optional for visitors) */}
      <section className="rounded-xl border border-[#E3E6E1] bg-white">
        <button
          type="button"
          onClick={() => setShowAdvancedForecast((prev) => !prev)}
          aria-expanded={showAdvancedForecast}
          className="flex min-h-[52px] w-full items-center justify-between gap-3 px-5 py-3.5 text-left cursor-pointer hover:bg-[#FAFAF7]"
        >
          <span className="flex items-center gap-2.5">
            <TrendingUp className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
            <span className="font-display text-sm font-bold text-[#18221D]">
              Detailed Queue Outlook (Next 60 Minutes · Sample)
            </span>
          </span>
          {showAdvancedForecast ? (
            <ChevronUp className="h-5 w-5 text-[#46534D]" strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <ChevronDown className="h-5 w-5 text-[#46534D]" strokeWidth={1.75} aria-hidden="true" />
          )}
        </button>

        {showAdvancedForecast ? (
          <div className="border-t border-[#E3E6E1] p-5">
            <p className="text-xs text-[#46534D]">
              Estimated wait times comparing your recommended entrance against the busiest entrance over the next hour.
            </p>
            <div className="mt-4 h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={selectedVenue.gateFlow.congestionForecast}
                  margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E3E6E1" vertical={false} />
                  <XAxis
                    dataKey="window"
                    tick={{ fill: '#46534D', fontSize: 12 }}
                    axisLine={{ stroke: '#E3E6E1' }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: '#46534D', fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
                    unit="m"
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E3E6E1',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Line
                    type="monotone"
                    dataKey="recommendedWait"
                    name="Recommended Entrance (min)"
                    stroke="#142D25"
                    strokeWidth={2.5}
                    dot={{ r: 4, fill: '#B9F34D', stroke: '#142D25' }}
                  />
                  <Line
                    type="monotone"
                    dataKey="peakGateWait"
                    name="Busiest Entrance (min)"
                    stroke="#B54B34"
                    strokeWidth={2}
                    strokeDasharray="4 4"
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : null}
      </section>

      <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-xs text-[#46534D]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
        <p>
          Preview mode: Wait times, forecasts, and ticket checks use sample data. Live gate sensors aren&apos;t connected yet.
        </p>
      </div>
    </div>
  );
}
