import { Info } from 'lucide-react';

export default function DemoBanner({ isAdminView = false }) {
  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2 text-xs ${
        isAdminView
          ? 'border-[#25473C] bg-[#142D25] text-[#DCE6E1]'
          : 'border-[#E3E6E1] bg-[#F2F4F0] text-[#35433D]'
      }`}
      role="status"
      aria-label="Demonstration mode notice"
    >
      <div className="flex items-center gap-2">
        <Info className="h-3.5 w-3.5 shrink-0 text-[#142D25] dark:text-[#B9F34D]" style={isAdminView ? { color: '#B9F34D' } : undefined} />
        <span>
          <strong className="font-semibold">Milestone 1 UI Shell</strong> · Displaying sample demonstration data. Backend APIs, authentication, and AI connect in Milestone 2.
        </span>
      </div>
      <span
        className={`rounded px-2 py-0.5 font-medium ${
          isAdminView ? 'bg-[#1F4237] text-[#B9F34D]' : 'bg-white text-[#142D25] border border-[#E3E6E1]'
        }`}
      >
        Demo Data
      </span>
    </div>
  );
}
