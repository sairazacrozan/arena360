import { Accessibility, CheckCircle2, Clock, QrCode, Ticket } from 'lucide-react';

function formatPassWindow(validFrom, validUntil, fallback) {
  if (!validUntil) return fallback;
  try {
    const fmt = new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
      timeZone: 'Asia/Kolkata',
    });
    const start = validFrom ? fmt.format(new Date(validFrom)) : '';
    const end = fmt.format(new Date(validUntil));
    return start ? `${start} – ${end} IST` : `Valid until ${end} IST`;
  } catch {
    return fallback;
  }
}

function getEntryStatusStyle(pass) {
  const entryStatus = pass?.entry_status;
  const validityStatus = pass?.validity_status;
  if (validityStatus === 'revoked' || entryStatus === 'revoked') {
    return {
      label: 'Revoked',
      cls: 'border border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]',
    };
  }
  if (validityStatus === 'expired' || entryStatus === 'expired' || pass?.is_currently_valid === false) {
    return {
      label: 'Expired',
      cls: 'border border-[#E8C5BA] bg-[#FDF3F0] text-[#7A2A18]',
    };
  }
  if (entryStatus === 'used') {
    return {
      label: 'Entered',
      cls: 'border border-[#C9DEC3] bg-[#F1FCE0] text-[#142D25]',
    };
  }
  return {
    label: 'Ready for Entry',
    cls: 'bg-[#1F4237] text-[#B9F34D]',
  };
}

export default function TicketCard({ pass, qrData = null, compact = false }) {
  const isBackendTicket = Boolean(pass.pass_code);
  const code = pass.pass_code || pass.code;
  const venueName = pass.venue_name || pass.venueName;
  const holderName = pass.holder_name || pass.holderName;
  const dateDisplay = formatPassWindow(
    pass.valid_from,
    pass.valid_until,
    pass.date_display || pass.dateDisplay
  );
  const entryBadge = isBackendTicket
    ? getEntryStatusStyle(pass)
    : { label: pass.status, cls: 'bg-[#1F4237] text-[#B9F34D]' };

  const locationColumns = Array.isArray(pass.locationColumns)
    ? pass.locationColumns
    : (pass.location_meta || '')
        .split('·')
        .slice(0, 3)
        .map((part, i) => ({
          label: ['Zone', 'Spot', 'Pass'][i] || 'Info',
          value: part.trim(),
        }));

  return (
    <div className="overflow-hidden rounded-xl border border-[#E3E6E1] bg-white">
      <div className="flex items-center justify-between border-b border-[#E3E6E1] bg-[#142D25] px-4 py-3 text-white">
        <div className="flex items-center gap-2">
          <Ticket className="h-4 w-4 text-[#B9F34D]" strokeWidth={1.75} aria-hidden="true" />
          <span className="font-display text-sm font-semibold">{pass.tier}</span>
        </div>
        <span className={`rounded px-2.5 py-0.5 text-[11px] font-semibold ${entryBadge.cls}`}>
          {entryBadge.label}
        </span>
      </div>

      <div className="p-4 sm:p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex-1 space-y-3">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-[#526059]">
                {pass.subtitle}
              </p>
              <h3 className="mt-0.5 font-display text-lg font-bold text-[#18221D]">
                {pass.title}
              </h3>
              <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-[#526059]">
                <span>{venueName}</span>
                <span aria-hidden="true">·</span>
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                  {dateDisplay}
                </span>
              </p>
            </div>

            {locationColumns.length > 0 ? (
              <div className="grid grid-cols-3 gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3">
                {locationColumns.map((col) => (
                  <div key={col.label}>
                    <span className="block text-[11px] text-[#526059]">{col.label}</span>
                    <span className="font-display text-sm font-bold text-[#18221D] sm:text-base">
                      {col.value}
                    </span>
                  </div>
                ))}
              </div>
            ) : null}

            {!compact ? (
              <div className="space-y-2 text-xs text-[#526059]">
                <div className="flex flex-wrap gap-x-6 gap-y-1">
                  <span>
                    Holder:{' '}
                    <strong className="font-medium text-[#18221D]">{holderName}</strong>
                  </span>
                  <span>
                    Valid Zone:{' '}
                    <strong className="font-medium text-[#18221D]">
                      {pass.valid_zone || 'General Access'}
                    </strong>
                  </span>
                  {pass.requires_accessible ? (
                    <span className="inline-flex items-center gap-1 font-semibold text-[#142D25]">
                      <Accessibility className="h-3.5 w-3.5" aria-hidden="true" />
                      Step-free routing required
                    </span>
                  ) : null}
                </div>

                {Array.isArray(pass.permitted_gate_names) &&
                pass.permitted_gate_names.length > 0 ? (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    <span className="font-semibold text-[#18221D]">Permitted entrances:</span>
                    {pass.permitted_gate_names.map((gName) => (
                      <span
                        key={gName}
                        className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 font-medium text-[#142D25]"
                      >
                        {gName}
                      </span>
                    ))}
                  </div>
                ) : null}

                {pass.entry_status === 'used' && pass.validated_gate_id ? (
                  <p className="inline-flex items-center gap-1.5 font-semibold text-[#142D25]">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    Validated at gate {pass.validated_gate_id}
                  </p>
                ) : null}
              </div>
            ) : null}
          </div>

          <div className="flex shrink-0 flex-col items-center justify-center rounded-lg border border-dashed border-[#CBD2CC] bg-[#FAFAF7] px-4 py-3 text-center">
            {qrData?.svg_markup ? (
              <div
                className="h-28 w-28 overflow-hidden rounded bg-[#FAFAF7] p-1 [&>svg]:h-full [&>svg]:w-full"
                aria-label={`Scannable QR code for pass ${code}`}
                dangerouslySetInnerHTML={{ __html: qrData.svg_markup }}
              />
            ) : (
              <QrCode className="h-14 w-14 text-[#142D25]" strokeWidth={1.5} aria-hidden="true" />
            )}
            <span className="mt-1.5 font-mono text-[11px] font-bold text-[#142D25]">
              {code}
            </span>
            {qrData?.qr_token ? (
              <span className="mt-0.5 max-w-[140px] truncate font-mono text-[10px] text-[#526059]">
                Token: {qrData.qr_token}
              </span>
            ) : (
              <span className="mt-0.5 text-[10px] font-medium text-[#526059]">
                {pass.is_demo ? 'Demo Pass' : 'Digital Pass'}
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
