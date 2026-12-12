import { CheckCircle2, QrCode } from 'lucide-react';

export default function TicketValidationCard({ validation, venueName }) {
  return (
    <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
            <QrCode className="h-5 w-5" strokeWidth={1.75} />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Digital Ticket Validation (Sample)
            </h2>
            <p className="text-xs text-[#526059]">
              {venueName} · Pass {validation.passCode}
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 rounded-md border border-[#B9F34D] bg-[#F1FCE0] px-2.5 py-1 text-xs font-semibold text-[#142D25]">
          <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={2} />
          Sample Pass Verified
        </span>
      </div>

      <div className="mt-4 grid gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3.5 text-xs sm:grid-cols-3">
        <div>
          <span className="block text-[#526059]">Pass Holder</span>
          <strong className="font-semibold text-[#18221D]">{validation.holderName}</strong>
        </div>
        <div>
          <span className="block text-[#526059]">Access Tier</span>
          <strong className="font-semibold text-[#18221D]">{validation.tier}</strong>
        </div>
        <div>
          <span className="block text-[#526059]">Valid Zone</span>
          <strong className="font-semibold text-[#18221D]">{validation.validForZone}</strong>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
        <span className="font-medium text-[#526059]">Eligible Entrances:</span>
        {validation.eligibleEntrances.map((gate) => (
          <span
            key={gate}
            className="rounded-md border border-[#E3E6E1] bg-white px-2.5 py-1 font-medium text-[#142D25]"
          >
            {gate}
          </span>
        ))}
      </div>
    </div>
  );
}
