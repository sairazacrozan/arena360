import { useEffect, useState } from 'react';
import { formatCountdownParts } from '../utils/formatters';

export function useCountdown(offsetMs) {
  const [targetTime] = useState(() => Date.now() + offsetMs);
  const [remainingMs, setRemainingMs] = useState(() => Math.max(0, targetTime - Date.now()));

  useEffect(() => {
    const timer = window.setInterval(() => {
      setRemainingMs(Math.max(0, targetTime - Date.now()));
    }, 1000);

    return () => window.clearInterval(timer);
  }, [targetTime]);

  return formatCountdownParts(remainingMs);
}
