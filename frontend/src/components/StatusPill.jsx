const TONE_MAP = {
  optimal: 'border-[#B9F34D] bg-[#F1FCE0] text-[#142D25]',
  normal: 'border-[#D5DDD7] bg-[#F2F4F0] text-[#18221D]',
  moderate: 'border-[#E6D5A7] bg-[#FDF9EC] text-[#5C4612]',
  attention: 'border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]',
};

export default function StatusPill({ label, tone = 'normal' }) {
  const classes = TONE_MAP[tone] || TONE_MAP.normal;
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${classes}`}
    >
      {label}
    </span>
  );
}
