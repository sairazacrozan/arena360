import { Clock } from 'lucide-react';
import { useCountdown } from '../hooks/useCountdown';

export default function CountdownBadge({ label, offsetMs }) {
  const countdown = useCountdown(offsetMs);

  return (
    <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-2.5">
      <span className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-[#526059]">
        <Clock className="h-3 w-3" strokeWidth={1.75} />
        {label}
      </span>
      <p className="mt-1 font-display text-sm font-bold tabular-nums text-[#18221D]">
        {countdown.hours}h : {countdown.minutes}m : {countdown.seconds}s
      </p>
    </div>
  );
}
