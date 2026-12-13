import { useContext, useEffect, useRef } from 'react';
import { RealtimeContext } from './realtimeContext';

export function useRealtime() {
  return useContext(RealtimeContext);
}

/**
 * Subscribe to specific WebSocket event types and invoke the latest callback
 * automatically without re-subscribing on every render.
 */
export function useRealtimeEvents(eventTypes, onEvent) {
  const { subscribe } = useRealtime();
  const handlerRef = useRef(onEvent);

  useEffect(() => {
    handlerRef.current = onEvent;
  }, [onEvent]);

  const eventKey = Array.isArray(eventTypes) ? eventTypes.join(',') : String(eventTypes || '');

  useEffect(() => {
    if (!eventKey) return undefined;
    const types = eventKey.split(',').filter(Boolean);
    return subscribe(types, (frame) => {
      if (handlerRef.current) {
        handlerRef.current(frame);
      }
    });
  }, [eventKey, subscribe]);
}
