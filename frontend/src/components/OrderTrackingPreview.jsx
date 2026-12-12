import { Bike, CheckCircle2, ChefHat, MapPin, PackageCheck, Utensils } from 'lucide-react';

const STAGE_ICONS = [ChefHat, PackageCheck, Bike, CheckCircle2];
const STAGE_HINTS = [
  'Kitchen is making your food fresh',
  'Packed and waiting for pickup',
  'Runner is walking to your spot',
  'Handed off at your spot',
];

export default function OrderTrackingPreview({ order }) {
  const currentStage = order.steps[order.currentStepIndex] || order.steps[0];
  const currentHint = STAGE_HINTS[order.currentStepIndex] || '';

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
                Active Order · {order.orderId}
              </h3>
              <span className="rounded-md border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-xs font-medium text-[#46534D]">
                Sample preview
              </span>
            </div>
            <p className="mt-0.5 text-sm text-[#46534D]">
              {order.vendorName} · {order.itemsSummary}
            </p>
          </div>
        </div>
        <span className="rounded-lg bg-[#142D25] px-3 py-1.5 text-xs font-semibold text-[#B9F34D]">
          {order.etaLabel}
        </span>
      </div>

      {/* 4 Clear Stages: Preparing, Ready, On the way, Delivered */}
      <ol className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="Order progress stages">
        {order.steps.map((step, idx) => {
          const isDone = idx <= order.currentStepIndex;
          const isCurrent = idx === order.currentStepIndex;
          const StageIcon = STAGE_ICONS[idx] || CheckCircle2;
          return (
            <li
              key={step}
              aria-current={isCurrent ? 'step' : undefined}
              className={`rounded-lg border p-3 ${
                isCurrent
                  ? 'border-[#142D25] bg-[#F1FCE0]'
                  : isDone
                    ? 'border-[#D5DDD7] bg-[#FAFAF7]'
                    : 'border-[#E3E6E1] bg-white'
              }`}
            >
              <div className="flex items-center gap-2">
                <span
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
                    isDone
                      ? 'bg-[#142D25] text-[#B9F34D]'
                      : 'border border-[#D8DED9] bg-[#FAFAF7] text-[#46534D]'
                  }`}
                >
                  <StageIcon className="h-4 w-4" strokeWidth={1.85} aria-hidden="true" />
                </span>
                <span
                  className={`text-xs font-bold ${
                    isDone ? 'text-[#142D25]' : 'text-[#46534D]'
                  }`}
                >
                  {idx + 1}. {step}
                </span>
              </div>
            </li>
          );
        })}
      </ol>

      <div className="mt-4 flex flex-col gap-2 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5 text-xs text-[#46534D] sm:flex-row sm:items-center sm:justify-between">
        <span className="inline-flex items-center gap-1.5">
          <MapPin className="h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
          <span>
            Delivering to:{' '}
            <strong className="font-semibold text-[#18221D]">{order.deliveryLocation}</strong>
          </span>
        </span>
        <span className="font-medium text-[#142D25]">
          {currentStage}: {currentHint}
        </span>
      </div>
    </div>
  );
}
