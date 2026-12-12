import { useState } from 'react';
import {
  Accessibility,
  ArrowLeftRight,
  CheckCircle2,
  Clock,
  DoorOpen,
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
import BackendPendingNotice from '../components/BackendPendingNotice';
import InteractiveVenueMap from '../components/InteractiveVenueMap';
import PageHeader from '../components/PageHeader';
import StatusPill from '../components/StatusPill';
import TicketValidationCard from '../components/TicketValidationCard';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';

function getTone(status) {
  if (status === 'Optimal') return 'optimal';
  if (status === 'Moderate') return 'moderate';
  return 'attention';
}

export default function StadiumGatesPage() {
  const { selectedVenue } = useVenue();
  const [filter, setFilter] = useState('all');

  const recommended =
    selectedVenue.accessPoints.find(
      (a) => a.id === selectedVenue.gateFlow.recommendedEntranceId
    ) || selectedVenue.accessPoints[0];
  const accessible =
    selectedVenue.accessPoints.find(
      (a) => a.id === selectedVenue.gateFlow.accessibleEntranceId
    ) || recommended;

  const visiblePoints = selectedVenue.accessPoints.filter((point) => {
    if (filter === 'eligible') return point.eligible;
    if (filter === 'accessible') return point.accessible;
    if (filter === 'fast') return point.waitMinutes <= 10;
    return true;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={selectedVenue.terminology.accessTitle}
        subtitle={selectedVenue.terminology.accessSubtitle}
      />

      <div className="rounded-xl border border-[#E3E6E1] bg-white p-4">
        <VenueSelector compact />
      </div>

      {/* Smart Recommendation + Estimated Time Saved + Redistribution */}
      <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-[#B9F34D] px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#142D25]">
                GateFlow Smart Recommendation
              </span>
              <span className="text-xs text-[#C6D5CE]">
                {selectedVenue.name} · Pass Eligible
              </span>
            </div>
            <h2 className="font-display text-2xl font-extrabold tracking-tight">
              Enter via {recommended.name} ({recommended.waitMinutes} min est. wait)
            </h2>
            <p className="text-sm text-[#DCE6E1]">
              {recommended.openCounters} · {recommended.detail}
            </p>
          </div>

          <div className="shrink-0 rounded-xl border border-[#25473C] bg-[#19382E] p-4 sm:min-w-[240px]">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#B9F34D]">
                <Timer className="h-3.5 w-3.5" strokeWidth={2} />
                Est. Queue Time Saved
              </span>
              <span className="rounded bg-[#142D25] px-1.5 py-0.5 text-[10px] text-[#C6D5CE]">
                Demo Est.
              </span>
            </div>
            <p className="mt-1.5 font-display text-3xl font-extrabold text-white">
              ~{selectedVenue.gateFlow.timeSavedMins} mins
            </p>
            <p className="mt-1 text-[11px] text-[#C6D5CE]">
              {selectedVenue.gateFlow.timeSavedNote}
            </p>
          </div>
        </div>

        {/* Dynamic Visitor Redistribution & Accessible Entrance Callout */}
        <div className="mt-5 grid gap-3 md:grid-cols-2">
          <div className="flex items-start gap-2.5 rounded-lg border border-[#25473C] bg-[#19382E] p-3 text-xs text-[#DCE6E1]">
            <ArrowLeftRight className="mt-0.5 h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={1.75} />
            <div>
              <p className="font-semibold text-white">Dynamic Visitor Redistribution</p>
              <p className="mt-0.5">{selectedVenue.gateFlow.redistributionNotice}</p>
            </div>
          </div>
          <div className="flex items-start gap-2.5 rounded-lg border border-[#25473C] bg-[#19382E] p-3 text-xs text-[#DCE6E1]">
            <Accessibility className="mt-0.5 h-4 w-4 shrink-0 text-[#B9F34D]" strokeWidth={1.75} />
            <div>
              <p className="font-semibold text-white">
                Accessible Entrance: {accessible.name} ({accessible.waitMinutes}m)
              </p>
              <p className="mt-0.5">{accessible.accessibilityDetail}</p>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Venue Map */}
      <InteractiveVenueMap venue={selectedVenue} />

      {/* Live Entrance Queue Monitoring */}
      <section className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-display text-lg font-bold text-[#18221D]">
              Live Entrance Queue Monitoring (Simulated)
            </h2>
            <p className="text-xs text-[#526059]">
              Compare wait times, queue depth, open counters, and accessibility across entrances.
            </p>
          </div>

          <div className="flex flex-wrap gap-1.5 rounded-lg border border-[#E3E6E1] bg-white p-1">
            {[
              { id: 'all', label: 'All Entrances' },
              { id: 'eligible', label: 'Eligible' },
              { id: 'accessible', label: 'Accessible' },
              { id: 'fast', label: 'Under 10m' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilter(tab.id)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  filter === tab.id
                    ? 'bg-[#142D25] text-white'
                    : 'text-[#526059] hover:bg-[#F2F4F0]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {visiblePoints.map((point) => (
            <article
              key={point.id}
              className={`rounded-xl border bg-white p-5 ${
                point.recommended
                  ? 'border-[#142D25] ring-1 ring-[#142D25]/10'
                  : 'border-[#E3E6E1]'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div
                    className={`flex h-10 w-10 items-center justify-center rounded-lg ${
                      point.recommended
                        ? 'bg-[#142D25] text-[#B9F34D]'
                        : 'bg-[#F2F4F0] text-[#142D25]'
                    }`}
                  >
                    <DoorOpen className="h-5 w-5" strokeWidth={1.75} />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-display text-base font-bold text-[#18221D]">
                        {point.name}
                      </h3>
                      {point.recommended ? (
                        <span className="rounded bg-[#B9F34D] px-2 py-0.5 text-[10px] font-bold uppercase text-[#142D25]">
                          Quickest
                        </span>
                      ) : null}
                    </div>
                    <p className="text-xs text-[#526059]">{point.zone}</p>
                  </div>
                </div>
                <StatusPill label={point.status} tone={getTone(point.status)} />
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3">
                <div>
                  <span className="flex items-center gap-1 text-[10px] text-[#526059]">
                    <Clock className="h-3 w-3" strokeWidth={1.75} />
                    Est. Wait
                  </span>
                  <span className="font-display text-base font-bold text-[#142D25]">
                    {point.waitMinutes} mins
                  </span>
                </div>
                <div>
                  <span className="block text-[10px] text-[#526059]">Queued</span>
                  <span className="font-display text-base font-bold text-[#18221D]">
                    {point.queueDepth}
                  </span>
                </div>
                <div>
                  <span className="block text-[10px] text-[#526059]">Counters</span>
                  <span className="font-display text-xs font-bold text-[#18221D]">
                    {point.openCounters}
                  </span>
                </div>
              </div>

              <div className="mt-3 space-y-1.5 text-xs text-[#526059]">
                <p className="flex items-center gap-1.5">
                  <CheckCircle2
                    className={`h-3.5 w-3.5 ${
                      point.eligible ? 'text-[#142D25]' : 'text-[#7A2A18]'
                    }`}
                    strokeWidth={1.75}
                  />
                  <span>
                    {point.eligible ? 'Eligible for active pass' : 'Alternate zone entrance'}
                  </span>
                </p>
                <p className="flex items-center gap-1.5">
                  <Accessibility className="h-3.5 w-3.5 text-[#142D25]" strokeWidth={1.75} />
                  <span>{point.accessibilityDetail}</span>
                </p>
              </div>
            </article>
          ))}
        </div>
      </section>

      {/* Congestion Prediction + Digital Ticket Validation */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <div>
                <h2 className="font-display text-base font-bold text-[#18221D]">
                  60-Minute Congestion Prediction (Simulated)
                </h2>
                <p className="text-xs text-[#526059]">
                  Projected wait time (minutes): recommended entrance vs. peak congested entrance
                </p>
              </div>
            </div>
          </div>

          <div className="mt-4 h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={selectedVenue.gateFlow.congestionForecast}
                margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E6E1" vertical={false} />
                <XAxis
                  dataKey="window"
                  tick={{ fill: '#526059', fontSize: 12 }}
                  axisLine={{ stroke: '#E3E6E1' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: '#526059', fontSize: 12 }}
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
                  name="Peak Congested Entrance (min)"
                  stroke="#B54B34"
                  strokeWidth={2}
                  strokeDasharray="4 4"
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>

        <div className="space-y-4 lg:col-span-5">
          <TicketValidationCard
            validation={selectedVenue.gateFlow.ticketValidation}
            venueName={selectedVenue.name}
          />
          <BackendPendingNotice
            title="Live congestion prediction & turnstile sync pending (Milestone 2)"
            description="GateFlow forecasts, real-time scanner validation, and automated visitor redistribution connect to FastAPI, Redis, and agentic workflows in Milestone 2."
          />
        </div>
      </div>
    </div>
  );
}
