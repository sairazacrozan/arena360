export default function DemoBanner({ isAdminView = false }) {
  if (isAdminView) {
    return (
      <div
        className="flex items-center justify-between border-b border-[#25473C] bg-[#142D25] px-4 py-1.5 text-[11px] text-[#DCE6E1]"
        role="status"
      >
        <span>Operations workspace · Simulated venue telemetry</span>
        <span className="rounded bg-[#1F4237] px-2 py-0.5 font-medium text-[#B9F34D]">
          Demo Mode
        </span>
      </div>
    );
  }

  return (
    <div className="flex items-center justify-end px-4 pt-3 sm:px-6 lg:px-8">
      <span
        className="inline-flex items-center gap-1.5 rounded-full border border-[#E3E6E1] bg-white px-2.5 py-1 text-[11px] font-medium text-[#526059]"
        role="status"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-[#142D25]" />
        Demo preview · Sample venue data
      </span>
    </div>
  );
}
