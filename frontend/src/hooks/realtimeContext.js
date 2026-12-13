import { createContext } from 'react';

export const RealtimeContext = createContext({
  status: 'polling',
  statusLabel: 'Periodic updates',
  isLive: false,
  lastEventAt: null,
  subscribe: () => () => {},
  reconnect: () => {},
});
