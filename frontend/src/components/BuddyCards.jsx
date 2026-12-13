import {
  Accessibility,
  ArrowRight,
  Bus,
  Car,
  CheckCircle2,
  Clock,
  Compass,
  MapPin,
  ShoppingBag,
  Sparkles,
  Ticket,
  UtensilsCrossed,
  XCircle,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { formatCurrency } from '../utils/formatters';

function CardIcon({ cardType }) {
  const props = { className: 'h-4 w-4', strokeWidth: 1.75, 'aria-hidden': true };
  switch (cardType) {
    case 'menu_items':
      return <UtensilsCrossed {...props} />;
    case 'entrance':
      return <Compass {...props} />;
    case 'shuttles':
      return <Bus {...props} />;
    case 'parking':
      return <Car {...props} />;
    case 'orders':
      return <ShoppingBag {...props} />;
    case 'passes':
      return <Ticket {...props} />;
    case 'visit_plan':
      return <Sparkles {...props} />;
    default:
      return <MapPin {...props} />;
  }
}

export function BuddyRecommendationCard({ card }) {
  const items = Array.isArray(card.items) ? card.items : [];

  return (
    <div className="rounded-xl border border-[#D8E2DC] bg-white p-3.5 text-[#18221D]">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#F1FCE0] text-[#142D25]">
            <CardIcon cardType={card.card_type} />
          </div>
          <div>
            <h4 className="font-display text-xs font-bold text-[#142D25]">
              {card.title}
            </h4>
            {card.subtitle ? (
              <p className="mt-0.5 text-[11px] text-[#46534D]">{card.subtitle}</p>
            ) : null}
          </div>
        </div>
        {card.badge ? (
          <span className="rounded-full border border-[#D5DDD6] bg-[#FAFAF7] px-2 py-0.5 text-[10px] font-semibold text-[#142D25]">
            {card.badge}
          </span>
        ) : null}
      </div>

      {items.length > 0 ? (
        <div className="mt-2.5 space-y-1.5">
          {items.map((item, idx) => {
            if (card.card_type === 'menu_items') {
              return (
                <div
                  key={item.menu_item_id || idx}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E6EAE4] bg-[#FAFAF7] px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-semibold text-[#18221D]">{item.name}</span>
                    <span className="ml-1.5 text-[11px] text-[#526059]">
                      · {item.vendor_name}
                    </span>
                    {item.dietary_label ? (
                      <span className="ml-2 rounded bg-[#EBF7DA] px-1.5 py-0.5 text-[10px] font-medium text-[#142D25]">
                        {item.dietary_label}
                      </span>
                    ) : null}
                  </div>
                  <span className="font-bold text-[#142D25]">
                    {formatCurrency(item.price_inr)}
                  </span>
                </div>
              );
            }

            if (card.card_type === 'entrance') {
              return (
                <div
                  key={item.gate_id || idx}
                  className={`rounded-lg border px-3 py-2 text-xs ${
                    item.is_alternative
                      ? 'border-[#E6EAE4] bg-[#FAFAF7]'
                      : 'border-[#B9F34D] bg-[#F6FDEA]'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#142D25]">
                      {item.is_alternative ? `Alternative: ${item.name}` : item.name}
                    </span>
                    <span className="font-bold text-[#142D25]">
                      {item.wait_display} ({item.walk_time_mins} min walk)
                    </span>
                  </div>
                  {item.directions ? (
                    <p className="mt-1 text-[11px] text-[#46534D]">{item.directions}</p>
                  ) : null}
                  {item.is_accessible ? (
                    <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-[#142D25]">
                      <Accessibility className="h-3.5 w-3.5" aria-hidden="true" />
                      {item.accessibility_detail || 'Step-free accessible route'}
                    </p>
                  ) : null}
                </div>
              );
            }

            if (card.card_type === 'shuttles') {
              return (
                <div
                  key={item.shuttle_id || idx}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E6EAE4] bg-[#FAFAF7] px-3 py-2 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#18221D]">{item.route_name}</div>
                    <div className="text-[11px] text-[#526059]">
                      {item.departure_window} {item.bay ? `· ${item.bay}` : ''}
                      {item.is_accessible ? ' · Step-free' : ''}
                    </div>
                  </div>
                  <span className="rounded-full bg-[#F1FCE0] px-2.5 py-0.5 font-semibold text-[#142D25]">
                    {item.seats_remaining} seats left
                  </span>
                </div>
              );
            }

            if (card.card_type === 'parking') {
              return (
                <div
                  key={item.parking_id || idx}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E6EAE4] bg-[#FAFAF7] px-3 py-2 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#18221D]">{item.zone_name}</div>
                    <div className="text-[11px] text-[#526059]">
                      {item.walking_time_mins} min walk · {item.operating_status}
                    </div>
                  </div>
                  <span className="font-semibold text-[#142D25]">
                    {item.available_spaces} bays open
                  </span>
                </div>
              );
            }

            if (card.card_type === 'orders') {
              return (
                <div
                  key={item.order_id || idx}
                  className="rounded-lg border border-[#E6EAE4] bg-[#FAFAF7] px-3 py-2 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-bold text-[#142D25]">
                      {item.order_reference}
                    </span>
                    <span className="rounded bg-[#EBF7DA] px-2 py-0.5 text-[11px] font-semibold text-[#142D25]">
                      {item.status_label}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-[#46534D]">
                    {item.vendor_name} · {formatCurrency(item.total_inr)} · {item.status_message}
                  </p>
                </div>
              );
            }

            if (card.card_type === 'passes') {
              return (
                <div
                  key={item.ticket_id || idx}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E6EAE4] bg-[#FAFAF7] px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-mono font-bold text-[#142D25]">
                      {item.pass_code}
                    </span>
                    <span className="ml-2 text-[#18221D]">{item.title}</span>
                  </div>
                  <span className="rounded bg-[#EBF7DA] px-2 py-0.5 text-[11px] font-semibold text-[#142D25]">
                    {item.validity_status === 'expired'
                      ? 'Expired'
                      : item.validity_status === 'revoked'
                        ? 'Revoked'
                        : item.entry_status === 'used'
                          ? 'Entered'
                          : item.status}
                  </span>
                </div>
              );
            }

            if (card.card_type === 'concession_stock') {
              return (
                <div
                  key={item.menu_item_id || idx}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E6EAE4] bg-[#FAFAF7] px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-semibold text-[#18221D]">{item.name}</span>
                    <span className="ml-1.5 text-[11px] text-[#526059]">
                      · {item.vendor_name}
                    </span>
                  </div>
                  <span className="font-semibold text-[#142D25]">
                    {formatCurrency(item.price_inr)} ·{' '}
                    {item.in_stock ? `${item.stock_quantity} left` : 'Unavailable'}
                  </span>
                </div>
              );
            }

            return (
              <div
                key={`step-${idx}`}
                className="rounded-lg border border-[#E6EAE4] bg-[#FAFAF7] px-3 py-2 text-xs"
              >
                <span className="font-semibold text-[#142D25]">
                  {item.label || item.step}:{' '}
                </span>
                <span className="text-[#46534D]">{item.detail}</span>
              </div>
            );
          })}
        </div>
      ) : null}

      {card.cta_label && card.cta_path ? (
        <div className="mt-2.5">
          <Link
            to={card.cta_path}
            className="inline-flex min-h-[36px] items-center gap-1.5 text-xs font-semibold text-[#142D25] underline-offset-2 hover:underline"
          >
            {card.cta_label}
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      ) : null}
    </div>
  );
}

export function BuddyPendingActionCard({
  action,
  outcome,
  busyActionId,
  onConfirm,
  onCancel,
}) {
  const isBusy = busyActionId === action.action_id;
  const currentStatus = outcome?.status || action.status || 'pending';
  const details = action.details || {};

  return (
    <div
      data-testid="buddy-pending-action-card"
      data-action-id={action.action_id}
      data-action-status={currentStatus}
      className="rounded-xl border-2 border-[#142D25] bg-[#FAFAF7] p-4 text-[#18221D]"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <span className="inline-flex items-center gap-1 rounded-full bg-[#B9F34D] px-2.5 py-0.5 text-[10px] font-bold text-[#142D25]">
            {currentStatus === 'pending'
              ? 'Confirmation Required'
              : currentStatus === 'confirmed'
                ? 'Confirmed'
                : currentStatus === 'cancelled'
                  ? 'Cancelled'
                  : 'Expired'}
          </span>
          <h4 className="mt-1.5 font-display text-sm font-bold text-[#142D25]">
            {action.title}
          </h4>
          <p className="mt-0.5 text-xs text-[#46534D]">{action.summary}</p>
        </div>
        {typeof action.total_inr === 'number' ? (
          <div className="text-right">
            <span className="text-[10px] font-semibold uppercase tracking-wide text-[#526059]">
              Server Total
            </span>
            <p className="font-display text-base font-extrabold text-[#142D25]">
              {formatCurrency(action.total_inr)}
            </p>
          </div>
        ) : null}
      </div>

      {action.action_type === 'food_order' && Array.isArray(details.items) ? (
        <div className="mt-3 space-y-1 rounded-lg border border-[#E3E6E1] bg-white p-2.5 text-xs">
          {details.items.map((it, idx) => (
            <div key={`${it.menu_item_id}-${idx}`} className="flex justify-between gap-2">
              <span>
                {it.quantity}x {it.name}{' '}
                <span className="text-[#526059]">({it.vendor_name})</span>
              </span>
              <span className="font-semibold">{formatCurrency(it.line_total_inr)}</span>
            </div>
          ))}
          <div className="border-t border-[#E3E6E1] pt-1.5 text-[11px] text-[#526059]">
            Delivery to: <strong className="text-[#18221D]">{details.delivery_location_label}</strong> ·{' '}
            {details.scheduled_for_label} (Simulated payment)
          </div>
        </div>
      ) : null}

      {action.action_type === 'shuttle_reservation' ? (
        <div className="mt-3 space-y-1 rounded-lg border border-[#E3E6E1] bg-white p-2.5 text-xs text-[#46534D]">
          <div>
            Route: <strong className="text-[#18221D]">{details.route_name}</strong>
          </div>
          <div>
            Pickup: {details.pickup_location} · Bay {details.bay} ({details.departure_window})
          </div>
          <div>
            Seats: <strong className="text-[#18221D]">{details.seats_reserved}</strong>
            {details.is_shuttle_accessible ? ' · Wheelchair accessible' : ''}
          </div>
        </div>
      ) : null}

      {currentStatus === 'confirmed' && outcome ? (
        <div className="mt-3 rounded-lg border border-[#B9F34D] bg-[#F1FCE0] p-3 text-xs text-[#142D25]">
          <div className="flex items-center gap-1.5 font-bold">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{outcome.message}</span>
          </div>
          <p className="mt-1 font-mono text-[11px]">
            Reference: <strong>{outcome.transaction_reference}</strong>
            {Array.isArray(outcome.secondary_references) && outcome.secondary_references.length > 0 ? (
              <span className="ml-2 text-[#35433D]">
                ({outcome.secondary_references.join(', ')})
              </span>
            ) : null}
          </p>
          <Link
            to={outcome.destination_path}
            className="mt-2 inline-flex min-h-[36px] items-center gap-1.5 font-semibold text-[#142D25] underline"
          >
            {outcome.destination_label}
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      ) : currentStatus === 'cancelled' ? (
        <div className="mt-3 flex items-center gap-1.5 rounded-lg border border-[#E3E6E1] bg-white px-3 py-2 text-xs text-[#526059]">
          <XCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{outcome?.message || 'Cancelled. No order or reservation was placed.'}</span>
        </div>
      ) : currentStatus === 'expired' ? (
        <div className="mt-3 flex items-center gap-1.5 rounded-lg border border-[#E6C7C2] bg-[#FDF3F0] px-3 py-2 text-xs text-[#7A2A18]">
          <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Action preview expired. Ask Arena Buddy to prepare a new one.</span>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isBusy}
            onClick={() => onConfirm(action.action_id)}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-bold text-[#B9F34D] transition-opacity hover:opacity-95 disabled:opacity-50 cursor-pointer"
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {isBusy ? 'Processing...' : 'Confirm'}
          </button>
          <button
            type="button"
            disabled={isBusy}
            onClick={() => onCancel(action.action_id)}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-[#D8DED9] bg-white px-4 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#F2F4F0] disabled:opacity-50 cursor-pointer"
          >
            <XCircle className="h-4 w-4" aria-hidden="true" />
            Cancel
          </button>
        </div>
      )}
    </div>
  );
}
