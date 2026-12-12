export function formatCurrency(amount) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(Number(amount));
}

export function formatNumber(value) {
  return new Intl.NumberFormat('en-IN').format(value);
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

export function getFriendlyQueueLabel(status) {
  if (status === 'Closed') return 'Closed';
  if (status === 'Restricted') return 'Staff / Restricted';
  if (status === 'Optimal') return 'Short Queue';
  if (status === 'Moderate') return 'Moderate Queue';
  return 'Very Busy';
}

export function getQueueTone(status) {
  if (status === 'Optimal') return 'optimal';
  if (status === 'Moderate') return 'moderate';
  if (status === 'Closed' || status === 'Restricted') return 'normal';
  return 'attention';
}

/**
 * Selects the fastest eligible entrance that is neither closed nor restricted.
 */
export function getRecommendedEntrance(venue) {
  const eligibleOpen = venue.accessPoints.filter(
    (point) =>
      point.eligible &&
      !point.closed &&
      !point.restricted &&
      point.status !== 'Closed'
  );
  if (eligibleOpen.length === 0) {
    return venue.accessPoints[0];
  }
  const preferred = eligibleOpen.find(
    (point) => point.id === venue.gateFlow.recommendedEntranceId
  );
  if (preferred) return preferred;
  return [...eligibleOpen].sort((a, b) => a.waitMinutes - b.waitMinutes)[0];
}

export function getAccessibleEntrance(venue) {
  const accessibleOpen = venue.accessPoints.filter(
    (point) =>
      point.accessible &&
      point.eligible &&
      !point.closed &&
      !point.restricted &&
      point.status !== 'Closed'
  );
  if (accessibleOpen.length === 0) {
    return getRecommendedEntrance(venue);
  }
  const preferred = accessibleOpen.find(
    (point) => point.id === venue.gateFlow.accessibleEntranceId
  );
  if (preferred) return preferred;
  return [...accessibleOpen].sort((a, b) => a.waitMinutes - b.waitMinutes)[0];
}
