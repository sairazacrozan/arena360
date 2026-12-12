import { Check, MapPin, PackageCheck } from 'lucide-react';

export default function OrderTrackingPreview({ order }) {
  return (
    <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#F1FCE0] text-[#142D25]">
            <PackageCheck className="h-5 w-5" strokeWidth={1.75} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="font-display text-base font-bold text-[#18221D]">
                SeatServe Tracking · {order.orderId}
              </h3>
              <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[10px] font-medium text-[#526059]">
                Sample Order
              </span>
            </div>
            <p className="text-xs text-[#526059]">
              {order.vendorName} · {order.itemsSummary}
            </p>
          </div>
        </div>
        <span className="rounded-md bg-[#142D25] px-2.5 py-1 text-xs font-semibold text-[#B9F34D]">
          {order.etaLabel}
        </span>
      </div>

      {/* Stepper */}
      <div className="mt-5 grid grid-cols-4 gap-2">
        {order.steps.map((step, idx) => {
          const isDone = idx <= order.currentStepIndex;
          const isCurrent = idx === order.currentStepIndex;
          return (
            <div key={step} className="space-y-1.5">
              <div className="flex items-center gap-1.5">
                <span
                  className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                    isDone
                      ? 'bg-[#142D25] text-[#B9F34D]'
                      : 'border border-[#D8DED9] bg-[#FAFAF7] text-[#526059]'
                  }`}
                >
                  {isDone ? <Check className="h-3 w-3" strokeWidth={2.5} /> : idx + 1}
                </span>
                <div
                  className={`h-1 flex-1 rounded-full ${
                    idx < order.steps.length - 1
                      ? idx < order.currentStepIndex
                        ? 'bg-[#142D25]'
                        : 'bg-[#E3E6E1]'
                      : 'bg-transparent'
                  }`}
                />
              </div>
              <p
                className={`text-[11px] leading-tight ${
                  isCurrent
                    ? 'font-semibold text-[#142D25]'
                    : isDone
                      ? 'font-medium text-[#18221D]'
                      : 'text-[#526059]'
                }`}
              >
                {step}
              </p>
            </div>
          );
        })}
      </div>

      <div className="mt-4 flex items-center gap-1.5 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3 py-2 text-xs text-[#526059]">
        <MapPin className="h-3.5 w-3.5 shrink-0 text-[#142D25]" strokeWidth={1.75} />
        <span>
          Delivering to:{' '}
          <strong className="font-medium text-[#18221D]">{order.deliveryLocation}</strong>
        </span>
      </div>
    </div>
  );
}
