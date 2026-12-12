import { useState } from 'react';
import {
  Ban,
  Bike,
  CheckCircle2,
  ChefHat,
  Clock,
  MapPin,
  PackageCheck,
  Utensils,
} from 'lucide-react';
import { formatCurrency } from '../utils/formatters';

const TIMELINE_STAGES = [
  { key: 'pending', label: 'Pending', Icon: Clock },
  { key: 'accepted', label: 'Accepted', Icon: CheckCircle2 },
  { key: 'preparing', label: 'Preparing', Icon: ChefHat },
  { key: 'ready', label: 'Ready', Icon: PackageCheck },
  { key: 'on_the_way', label: 'On the way', Icon: Bike },
  { key: 'delivered', label: 'Delivered', Icon: CheckCircle2 },
];

export default function OrderTrackingPreview({
  order,
  onCancelOrder = null,
  isCancelling = false,
}) {
  const [confirmCancelOpen, setConfirmCancelOpen] = useState(false);

  if (!order) {
    return null;
  }

  // Normalize both real backend OrderDetailSchema and static SSR fallback
  const isBackendOrder = Boolean(order.order_reference);
  const orderRef = order.order_reference || order.orderId;
  const vendorName = order.vendor_name || order.vendorName;
  const locationLabel = order.delivery_location_label || order.deliveryLocation;
  const statusKey = order.status || 'on_the_way';
  const statusLabel = order.status_label || 'Active Order';
  const statusMessage =
    order.status_message ||
    'Sample order preview. Place an order in Food & Drinks to track it live.';
  const scheduledLabel = order.scheduled_for_label || order.deliveryMode || 'Now';
  const totalInr = order.total_inr !== undefined ? Number(order.total_inr) : null;
  const itemsList = Array.isArray(order.items) ? order.items : null;
  const deliveryInfo = order.delivery || null;

  const activeStageIndex = TIMELINE_STAGES.findIndex((s) => s.key === statusKey);

  return (
    <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-[#F1FCE0] text-[#142D25]">
            <Utensils className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-display text-base font-bold text-[#18221D]">
                Order {orderRef}
              </h3>
              {order.checkout_reference ? (
                <span className="rounded-md border border-[#C9DEC3] bg-[#F1FCE0] px-2 py-0.5 font-mono text-xs font-semibold text-[#142D25]">
                  {order.checkout_reference}
                </span>
              ) : null}
              <span className="rounded-md border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-xs font-medium text-[#46534D]">
                {isBackendOrder ? 'Database Demo Order' : 'Sample preview'}
              </span>
            </div>
            <p className="mt-0.5 text-sm text-[#46534D]">
              {vendorName} · {scheduledLabel}
            </p>
          </div>
        </div>

        <span
          className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
            statusKey === 'cancelled'
              ? 'border border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]'
              : 'bg-[#142D25] text-[#B9F34D]'
          }`}
        >
          {statusLabel}
        </span>
      </div>

      {/* Clear Human-Friendly Message */}
      <p className="mt-4 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5 text-sm font-medium text-[#18221D]">
        {statusMessage}
      </p>

      {/* Status Timeline or Cancelled Notice */}
      {statusKey === 'cancelled' ? (
        <div className="mt-4 flex items-center gap-2.5 rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] p-3 text-xs text-[#7A2A18]">
          <Ban className="h-4 w-4 shrink-0" strokeWidth={2} aria-hidden="true" />
          <span>This order was cancelled before preparation began.</span>
        </div>
      ) : (
        <ol
          className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6"
          aria-label="Order lifecycle timeline"
        >
          {TIMELINE_STAGES.map((stage, idx) => {
            const isDone = activeStageIndex >= idx;
            const isCurrent = activeStageIndex === idx;
            const StageIcon = stage.Icon;
            return (
              <li
                key={stage.key}
                aria-current={isCurrent ? 'step' : undefined}
                className={`rounded-lg border p-2.5 ${
                  isCurrent
                    ? 'border-[#142D25] bg-[#F1FCE0]'
                    : isDone
                      ? 'border-[#D5DDD7] bg-[#FAFAF7]'
                      : 'border-[#E3E6E1] bg-white'
                }`}
              >
                <div className="flex items-center gap-2">
                  <span
                    className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${
                      isDone
                        ? 'bg-[#142D25] text-[#B9F34D]'
                        : 'border border-[#D8DED9] bg-[#FAFAF7] text-[#46534D]'
                    }`}
                  >
                    <StageIcon className="h-3.5 w-3.5" strokeWidth={1.85} aria-hidden="true" />
                  </span>
                  <span
                    className={`text-xs font-semibold leading-tight ${
                      isDone ? 'text-[#142D25]' : 'text-[#46534D]'
                    }`}
                  >
                    {stage.label}
                  </span>
                </div>
              </li>
            );
          })}
        </ol>
      )}

      {/* Items, Delivery Location, Runner & Cancellation */}
      <div className="mt-4 space-y-2.5 border-t border-[#E3E6E1] pt-4 text-xs text-[#46534D]">
        {itemsList && itemsList.length > 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-medium text-[#18221D]">
              {itemsList.map((i) => `${i.quantity}× ${i.name}`).join(', ')}
            </span>
            {totalInr !== null ? (
              <span className="font-display text-sm font-bold text-[#142D25]">
                {formatCurrency(totalInr)}
              </span>
            ) : null}
          </div>
        ) : (
          <p className="text-[#46534D]">{order.itemsSummary}</p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5">
            <MapPin className="h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
            <span>
              Delivering to:{' '}
              <strong className="font-semibold text-[#18221D]">{locationLabel}</strong>
            </span>
          </span>

          {deliveryInfo?.runner_name ? (
            <span className="inline-flex items-center gap-1.5 font-medium text-[#142D25]">
              <Bike className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              Runner: {deliveryInfo.runner_name} (~{deliveryInfo.estimated_walk_mins}m walk)
            </span>
          ) : null}
        </div>

        {order.can_cancel && onCancelOrder ? (
          <div className="pt-2">
            {!confirmCancelOpen ? (
              <button
                type="button"
                onClick={() => setConfirmCancelOpen(true)}
                disabled={isCancelling}
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] px-3.5 py-2 text-xs font-semibold text-[#7A2A18] hover:bg-[#fae7e1] cursor-pointer"
              >
                Cancel Order
              </button>
            ) : (
              <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] p-3">
                <span className="text-xs font-semibold text-[#7A2A18]">
                  Cancel this order before preparation begins?
                </span>
                <button
                  type="button"
                  disabled={isCancelling}
                  onClick={async () => {
                    await onCancelOrder(order.id);
                    setConfirmCancelOpen(false);
                  }}
                  className="min-h-[40px] rounded-md bg-[#7A2A18] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer disabled:opacity-60"
                >
                  {isCancelling ? 'Cancelling...' : 'Yes, cancel order'}
                </button>
                <button
                  type="button"
                  disabled={isCancelling}
                  onClick={() => setConfirmCancelOpen(false)}
                  className="min-h-[40px] rounded-md border border-[#D8DED9] bg-white px-3 py-1.5 text-xs font-semibold text-[#18221D] cursor-pointer"
                >
                  Keep order
                </button>
              </div>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}
