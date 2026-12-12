export default function PageHeader({ title, subtitle, action, demoTag = 'Sample data' }) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <div className="flex items-center gap-2.5">
          <h1 className="font-display text-2xl font-bold tracking-tight text-[#18221D] sm:text-3xl">
            {title}
          </h1>
          {demoTag ? (
            <span className="rounded border border-[#E3E6E1] bg-white px-2 py-0.5 text-[11px] font-medium text-[#526059]">
              {demoTag}
            </span>
          ) : null}
        </div>
        {subtitle ? (
          <p className="mt-1 text-sm text-[#526059]">{subtitle}</p>
        ) : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
