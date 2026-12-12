export default function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  accent = false,
}) {
  return (
    <div
      className={`rounded-xl border p-4 sm:p-5 ${
        accent
          ? 'border-[#142D25] bg-[#142D25] text-white'
          : 'border-[#E3E6E1] bg-white text-[#18221D]'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <span
          className={`text-xs font-medium uppercase tracking-wider ${
            accent ? 'text-[#C6D5CE]' : 'text-[#526059]'
          }`}
        >
          {label}
        </span>
        {Icon ? (
          <div
            className={`flex h-8 w-8 items-center justify-center rounded-lg ${
              accent ? 'bg-[#1F4237] text-[#B9F34D]' : 'bg-[#F2F4F0] text-[#142D25]'
            }`}
          >
            <Icon className="h-4 w-4" strokeWidth={1.75} />
          </div>
        ) : null}
      </div>
      <div className="mt-3 font-display text-2xl font-bold tracking-tight sm:text-[26px]">
        {value}
      </div>
      {hint ? (
        <p className={`mt-1 text-xs ${accent ? 'text-[#C6D5CE]' : 'text-[#526059]'}`}>
          {hint}
        </p>
      ) : null}
    </div>
  );
}
