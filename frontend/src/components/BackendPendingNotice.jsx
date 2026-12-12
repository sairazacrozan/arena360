import { Clock } from 'lucide-react';

export default function BackendPendingNotice({ title, description }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-[#D8DED9] bg-[#F2F4F0] p-3.5 text-sm text-[#18221D]">
      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-white text-[#142D25] border border-[#E3E6E1]">
        <Clock className="h-4 w-4" strokeWidth={1.75} />
      </div>
      <div>
        <p className="font-medium text-[#18221D]">{title}</p>
        <p className="mt-0.5 text-xs leading-relaxed text-[#526059]">{description}</p>
      </div>
    </div>
  );
}
