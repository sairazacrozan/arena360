import { AlertTriangle, Ban, CheckCircle2, Clock } from 'lucide-react';

const TONE_MAP = {
  optimal: {
    classes: 'border-[#B9F34D] bg-[#F1FCE0] text-[#142D25]',
    Icon: CheckCircle2,
  },
  normal: {
    classes: 'border-[#D5DDD7] bg-[#F2F4F0] text-[#18221D]',
    Icon: Ban,
  },
  moderate: {
    classes: 'border-[#E6D5A7] bg-[#FDF9EC] text-[#5C4612]',
    Icon: Clock,
  },
  attention: {
    classes: 'border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]',
    Icon: AlertTriangle,
  },
};

export default function StatusPill({ label, tone = 'normal', showIcon = true }) {
  const entry = TONE_MAP[tone] || TONE_MAP.normal;
  const Icon = entry.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium ${entry.classes}`}
    >
      {showIcon ? <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={2} aria-hidden="true" /> : null}
      <span>{label}</span>
    </span>
  );
}
