import { useRealtime } from '../hooks/useRealtime';

export default function DemoBanner({ isAdminView = false }) {
  const { status, statusLabel } = useRealtime();

  const dotColorClass =
    status === 'live'
      ? isAdminView
        ? 'bg-[#B9F34D]'
        : 'bg-[#15803D]'
      : status === 'reconnecting'
        ? 'bg-[#D97706]'
        : isAdminView
          ? 'bg-[#9BB0A6]'
          : 'bg-[#526059]';

  if (isAdminView) {
    return (
      <div
        className="flex flex-wrap items-center justify-between gap-2 border-b border-[#25473C] bg-[#142D25] px-4 py-1.5 text-[11px] text-[#DCE6E1]"
        role="status"
      >
        <span>Operations workspace · Database-backed demo records (not live sensor hardware)</span>
        <div className="flex items-center gap-2">
          <span
            data-testid="realtime-status-indicator"
            data-realtime-status={status}
            className="inline-flex items-center gap-1.5 rounded bg-[#1F4237] px-2 py-0.5 font-medium text-[#DCE6E1]"
          >
            <span className={`h-1.5 w-1.5 rounded-full ${dotColorClass}`} aria-hidden="true" />
            {statusLabel}
          </span>
          <span className="rounded bg-[#1F4237] px-2 py-0.5 font-medium text-[#B9F34D]">
            Demo Data
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center justify-end gap-2 px-4 pt-3 sm:px-6 lg:px-8">
      <span
        data-testid="realtime-status-indicator"
        data-realtime-status={status}
        className="inline-flex items-center gap-1.5 rounded-full border border-[#E3E6E1] bg-white px-2.5 py-1 text-[11px] font-medium text-[#35433D]"
        role="status"
      >
        <span className={`h-1.5 w-1.5 rounded-full ${dotColorClass}`} aria-hidden="true" />
        {statusLabel}
      </span>
      <span
        className="inline-flex items-center gap-1.5 rounded-full border border-[#E3E6E1] bg-white px-2.5 py-1 text-[11px] font-medium text-[#46534D]"
        role="status"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-[#142D25]" aria-hidden="true" />
        Demo records
      </span>
    </div>
  );
}
