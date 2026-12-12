import {
  Activity,
  AlertTriangle,
  Bus,
  Clock,
  DoorOpen,
  Shield,
  UserCheck,
  Users,
  UtensilsCrossed,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import BackendPendingNotice from '../components/BackendPendingNotice';
import StatCard from '../components/StatCard';
import StatusPill from '../components/StatusPill';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';
import { formatNumber } from '../utils/formatters';

function getQueueTone(status) {
  if (status === 'Optimal') return 'optimal';
  if (status === 'Moderate') return 'moderate';
  return 'attention';
}

export default function AdminCommandCenterPage() {
  const { selectedVenue } = useVenue();
  const { admin, vendorBoard, runnerDispatches } = selectedVenue.operations;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded bg-[#B9F34D] px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-[#142D25]">
                <Shield className="h-3 w-3" strokeWidth={2} />
                Venue Admin Command Center
              </span>
              <span className="rounded border border-[#2B5246] bg-[#19382E] px-2 py-0.5 text-[11px] font-medium text-[#C6D5CE]">
                GateFlow + SeatServe Telemetry (Simulated)
              </span>
            </div>
            <h1 className="mt-2 font-display text-2xl font-bold tracking-tight sm:text-3xl">
              {selectedVenue.name} — Operations
            </h1>
            <p className="mt-1 text-xs text-[#C6D5CE] sm:text-sm">
              {selectedVenue.eventTitle} · {selectedVenue.typeLabel} entry congestion & food delivery overview
            </p>
          </div>

          <div className="rounded-lg border border-[#25473C] bg-[#19382E] px-4 py-3 text-xs">
            <p className="font-semibold text-[#B9F34D]">Operations Role Preview</p>
            <p className="mt-0.5 text-[#DCE6E1]">Admin view (UI preview, no auth)</p>
          </div>
        </div>
      </section>

      <div className="rounded-xl border border-[#E3E6E1] bg-white p-4">
        <VenueSelector compact />
      </div>

      {/* KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Venue Occupancy"
          value={`${admin.occupancyPercent}%`}
          hint={`${formatNumber(admin.occupancyCount)} / ${formatNumber(admin.capacity)} guests (Demo)`}
          icon={Users}
          accent
        />
        <StatCard
          label="GateFlow Avg. Wait"
          value={`${admin.avgEntryWaitMins} mins`}
          hint={`${admin.congestionAlerts.length} active congestion alert(s)`}
          icon={Clock}
        />
        <StatCard
          label="SeatServe Active Orders"
          value={formatNumber(admin.activeSeatServeOrders)}
          hint={`Avg prep ${admin.avgOrderPrepMins} mins (Sample)`}
          icon={UtensilsCrossed}
        />
        <StatCard
          label="Shuttle Occupancy"
          value={`${admin.shuttleOccupancyPercent}%`}
          hint={`${formatNumber(admin.shuttleBookedSeats)} / ${formatNumber(admin.shuttleTotalSeats)} reserved seats`}
          icon={Bus}
        />
      </div>

      {/* Prominent Dual Operational Pillars: GateFlow Alerts & Staffing vs. SeatServe Operations */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* GateFlow Congestion Alerts & Entrance Status */}
        <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <DoorOpen className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h2 className="font-display text-base font-bold text-[#18221D]">
                GateFlow — Entry Congestion & Alerts
              </h2>
            </div>
            <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[11px] font-medium text-[#526059]">
              Simulated
            </span>
          </div>

          {/* Administrator Congestion Alerts */}
          <div className="space-y-2.5">
            {admin.congestionAlerts.map((alert) => (
              <div
                key={alert.id}
                className="rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] p-3.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-[#7A2A18]">
                    <AlertTriangle className="h-3.5 w-3.5" strokeWidth={2} />
                    {alert.title}
                  </span>
                  <StatusPill label={alert.severity} tone="attention" />
                </div>
                <p className="mt-1 text-[#35433D]">{alert.detail}</p>
                <p className="mt-1 text-[11px] text-[#526059]">
                  {alert.entrance} · {alert.timestamp}
                </p>
              </div>
            ))}
          </div>

          {/* Monitored Entrances */}
          <div className="space-y-2 pt-1">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#526059]">
              Monitored Entrances
            </p>
            {selectedVenue.accessPoints.map((point) => (
              <div
                key={point.id}
                className="flex items-center justify-between rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5"
              >
                <div>
                  <p className="text-sm font-semibold text-[#18221D]">{point.name}</p>
                  <p className="text-xs text-[#526059]">
                    {point.openCounters} · {point.queueDepth} queued
                  </p>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="font-display text-sm font-bold text-[#18221D]">
                    {point.waitMinutes}m
                  </span>
                  <StatusPill label={point.status} tone={getQueueTone(point.status)} />
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* SeatServe Food Delivery Operations */}
        <section className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <UtensilsCrossed className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h2 className="font-display text-base font-bold text-[#18221D]">
                SeatServe — Food Delivery Operations
              </h2>
            </div>
            <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[11px] font-medium text-[#526059]">
              Simulated
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[440px] text-left text-xs">
              <thead>
                <tr className="border-b border-[#E3E6E1] text-[#526059]">
                  <th className="pb-2 font-medium">Order</th>
                  <th className="pb-2 font-medium">Location ({selectedVenue.typeLabel})</th>
                  <th className="pb-2 font-medium">Vendor</th>
                  <th className="pb-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E3E6E1]">
                {vendorBoard.map((order) => (
                  <tr key={order.id}>
                    <td className="py-2.5 font-semibold text-[#18221D]">{order.id}</td>
                    <td className="py-2.5 text-[#526059]">{order.destinationLabel}</td>
                    <td className="py-2.5 text-[#18221D]">{order.vendorName}</td>
                    <td className="py-2.5">
                      <StatusPill
                        label={order.status}
                        tone={order.status === 'Ready for Runner' ? 'optimal' : 'normal'}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-2 border-t border-[#E3E6E1] pt-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#526059]">
              Active Runner Dispatches
            </p>
            {runnerDispatches.map((run) => (
              <div
                key={run.id}
                className="flex items-center justify-between rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5 text-xs"
              >
                <div>
                  <p className="font-semibold text-[#18221D]">
                    {run.id} → {run.dropoffLabel}
                  </p>
                  <p className="text-[#526059]">
                    Pickup: {run.pickupKiosk} · ~{run.walkMinutes}m walk
                  </p>
                </div>
                <StatusPill label={run.status} tone="normal" />
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Staff & Counter Allocation Recommendations + Arrival Curve + Activity Feed */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h2 className="font-display text-base font-bold text-[#18221D]">
                Staff & Counter Allocation
              </h2>
            </div>
            <span className="text-[11px] text-[#526059]">Demo Advisor</span>
          </div>

          <div className="mt-4 space-y-3">
            {admin.staffingRecommendations.map((rec) => (
              <div
                key={rec.id}
                className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#18221D]">{rec.target}</span>
                  <StatusPill
                    label={`${rec.priority} Priority`}
                    tone={rec.priority === 'High' ? 'attention' : 'moderate'}
                  />
                </div>
                <p className="mt-1.5 text-[#35433D]">{rec.action}</p>
                <div className="mt-2.5 flex items-center justify-between gap-2 border-t border-[#E3E6E1] pt-2">
                  <span className="font-medium text-[#142D25]">{rec.impact}</span>
                  <button
                    type="button"
                    disabled
                    title="Staffing dispatch connects in Milestone 2"
                    className="rounded border border-[#D8DED9] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#526059] cursor-not-allowed"
                  >
                    Approve (M2)
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-4">
          <h2 className="font-display text-base font-bold text-[#18221D]">
            Guest Arrival Curve (Demo)
          </h2>
          <p className="text-xs text-[#526059]">
            Cumulative guests inside {selectedVenue.name}
          </p>

          <div className="mt-4 h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={admin.arrivalSeries}
                margin={{ top: 10, right: 10, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E3E6E1" vertical={false} />
                <XAxis
                  dataKey="time"
                  tick={{ fill: '#526059', fontSize: 11 }}
                  axisLine={{ stroke: '#E3E6E1' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: '#526059', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v) =>
                    v >= 1000 ? `${(v / 1000).toFixed(1).replace(/\.0$/, '')}k` : String(v)
                  }
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    borderColor: '#E3E6E1',
                    borderRadius: '8px',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="guests"
                  name="Guests Inside"
                  stroke="#142D25"
                  strokeWidth={2}
                  fill="#B9F34D"
                  fillOpacity={0.35}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-xl border border-[#E3E6E1] bg-white p-5 lg:col-span-3">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Activity Log
            </h2>
          </div>

          <ul className="mt-4 divide-y divide-[#E3E6E1]">
            {admin.feed.map((entry) => (
              <li key={entry.id} className="py-3 first:pt-0 last:pb-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#142D25]">
                    {entry.area}
                  </span>
                  <StatusPill
                    label={entry.severity}
                    tone={entry.severity === 'Attention' ? 'attention' : 'normal'}
                  />
                </div>
                <p className="mt-1 text-xs leading-relaxed text-[#18221D]">
                  {entry.message}
                </p>
                <p className="mt-1 text-[11px] text-[#526059]">{entry.timestamp}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <BackendPendingNotice
        title="Live operational algorithms & agentic workflows pending (Milestone 2)"
        description="Congestion alerts, staffing allocation approvals, and SeatServe dispatch streams are simulated in Milestone 1. Real-time FastAPI + Redis + agentic orchestration connect in Milestone 2."
      />
    </div>
  );
}
