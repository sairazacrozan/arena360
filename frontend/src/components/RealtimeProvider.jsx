import { useCallback, useEffect, useMemo, useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import { RealtimeContext } from '../hooks/realtimeContext';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';
import { ArenaRealtimeClient, REALTIME_STATUS_LABELS } from '../services/realtimeClient';

export function RealtimeProvider({ children }) {
  const { isAuthenticated, accessToken } = useAuth();
  const { selectedVenueId } = useVenue();

  const [client] = useState(
    () =>
      new ArenaRealtimeClient({
        fetchTicket: (token) => apiClient.createWebSocketTicket(token),
        buildUrl: (ticket, venueId) => apiClient.getWebSocketUrl(ticket, venueId),
      })
  );

  const [status, setStatus] = useState('polling');
  const [lastEventAt, setLastEventAt] = useState(null);

  useEffect(() => {
    const unsubStatus = client.onStatusChange(setStatus);
    const unsubAll = client.subscribe('*', (frame) => {
      setLastEventAt(frame?.timestamp || new Date().toISOString());
    });

    const handleOffline = () => {
      client.disconnect();
    };
    const handleOnline = () => {
      if (isAuthenticated && accessToken && selectedVenueId) {
        client.connect({ accessToken, venueId: selectedVenueId });
      }
    };
    window.addEventListener('offline', handleOffline);
    window.addEventListener('online', handleOnline);

    return () => {
      window.removeEventListener('offline', handleOffline);
      window.removeEventListener('online', handleOnline);
      unsubStatus();
      unsubAll();
      client.disconnect();
    };
  }, [client, isAuthenticated, accessToken, selectedVenueId]);

  useEffect(() => {
    if (isAuthenticated && accessToken && selectedVenueId) {
      client.connect({
        accessToken,
        venueId: selectedVenueId,
      });
    } else {
      client.disconnect();
    }
  }, [client, isAuthenticated, accessToken, selectedVenueId]);

  const subscribe = useCallback(
    (eventTypes, handler) => client.subscribe(eventTypes, handler),
    [client]
  );

  const reconnect = useCallback(() => {
    client.reconnect();
  }, [client]);

  const value = useMemo(
    () => ({
      status,
      statusLabel: REALTIME_STATUS_LABELS[status] || REALTIME_STATUS_LABELS.polling,
      isLive: status === 'live',
      lastEventAt,
      subscribe,
      reconnect,
    }),
    [status, lastEventAt, subscribe, reconnect]
  );

  return (
    <RealtimeContext.Provider value={value}>
      {children}
    </RealtimeContext.Provider>
  );
}
