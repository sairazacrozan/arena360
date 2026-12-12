export function formatCurrency(amount) {
  return `£${Number(amount).toFixed(2)}`;
}

export function formatNumber(value) {
  return new Intl.NumberFormat('en-GB').format(value);
}

export function formatCountdownParts(remainingMs) {
  const safeMs = Math.max(0, remainingMs);
  const totalSeconds = Math.floor(safeMs / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;

  return {
    hours: String(hours).padStart(2, '0'),
    minutes: String(minutes).padStart(2, '0'),
    seconds: String(seconds).padStart(2, '0'),
  };
}
