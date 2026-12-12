import { QrCode, Ticket } from 'lucide-react';

export default function TicketCard({ pass, compact = false }) {
  return (
    <div className="overflow-hidden rounded-xl border border-[#E3E6E1] bg-white">
      <div className="flex items-center justify-between border-b border-[#E3E6E1] bg-[#142D25] px-4 py-3 text-white">
        <div className="flex items-center gap-2">
          <Ticket className="h-4 w-4 text-[#B9F34D]" strokeWidth={1.75} />
          <span className="font-display text-sm font-semibold">{pass.tier}</span>
        </div>
        <span className="rounded bg-[#1F4237] px-2 py-0.5 text-[11px] font-medium text-[#B9F34D]">
          {pass.status}
        </span>
      </div>

      <div className="p-4 sm:p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-3">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-[#526059]">
                {pass.subtitle}
              </p>
              <h3 className="mt-0.5 font-display text-lg font-bold text-[#18221D]">
                {pass.title}
              </h3>
              <p className="text-xs text-[#526059]">
                {pass.venueName} · {pass.dateDisplay}
              </p>
            </div>

            <div className="grid grid-cols-3 gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3">
              {pass.locationColumns.map((col) => (
                <div key={col.label}>
                  <span className="block text-[11px] text-[#526059]">{col.label}</span>
                  <span className="font-display text-base font-bold text-[#18221D]">
                    {col.value}
                  </span>
                </div>
              ))}
            </div>

            {!compact ? (
              <div className="flex flex-wrap gap-x-6 gap-y-1 text-xs text-[#526059]">
                <span>
                  Holder:{' '}
                  <strong className="font-medium text-[#18221D]">
                    {pass.holderName}
                  </strong>
                </span>
                {pass.meta.map((entry) => (
                  <span key={entry}>{entry}</span>
                ))}
              </div>
            ) : null}
          </div>

          <div className="flex shrink-0 flex-col items-center justify-center rounded-lg border border-dashed border-[#CBD2CC] bg-[#FAFAF7] px-4 py-3 text-center">
            <QrCode className="h-14 w-14 text-[#142D25]" strokeWidth={1.5} />
            <span className="mt-1.5 font-mono text-[10px] text-[#526059]">
              {pass.code}
            </span>
            <span className="mt-0.5 text-[10px] font-medium text-[#526059]">
              Sample Demo Pass
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
