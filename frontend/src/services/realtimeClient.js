/**
 * Reusable WebSocket real-time client for ARENA360.
 * Handles short-lived ticket auth, exponential backoff reconnects,
 * heartbeat pings, venue switching, and event_id deduplication.
 */

const DEFAULT_BASE_BACKOFF_MS = 1000;
const DEFAULT_MAX_BACKOFF_MS = 15000;
const DEFAULT_HEARTBEAT_MS = 20000;
const MAX_TRACKED_EVENT_IDS = 500;

export const REALTIME_STATUS_LABELS = {
  live: 'Live updates',
  reconnecting: 'Reconnecting',
  polling: 'Periodic updates',
};

export class ArenaRealtimeClient {
  constructor(options = {}) {
    this.fetchTicket = options.fetchTicket;
    this.buildUrl = options.buildUrl;
    this.WebSocketImpl =
      options.WebSocketImpl ||
      (typeof WebSocket !== 'undefined' ? WebSocket : null);
    this.baseBackoffMs = options.baseBackoffMs ?? DEFAULT_BASE_BACKOFF_MS;
    this.maxBackoffMs = options.maxBackoffMs ?? DEFAULT_MAX_BACKOFF_MS;
    this.heartbeatMs = options.heartbeatMs ?? DEFAULT_HEARTBEAT_MS;
    this.setTimer = options.setTimer || ((fn, ms) => setTimeout(fn, ms));
    this.clearTimer = options.clearTimer || ((id) => clearTimeout(id));
    this.setIntervalFn = options.setIntervalFn || ((fn, ms) => setInterval(fn, ms));
    this.clearIntervalFn = options.clearIntervalFn || ((id) => clearInterval(id));

    this.socket = null;
    this.status = 'polling';
    this.accessToken = null;
    this.venueId = null;
    this.shouldRun = false;
    this.reconnectAttempt = 0;
    this.reconnectTimer = null;
    this.heartbeatTimer = null;
    this.connectSequence = 0;

    this.seenEventOrder = [];
    this.seenEventSet = new Set();
    this.listeners = new Map();
    this.statusListeners = new Set();
  }

  onStatusChange(callback) {
    this.statusListeners.add(callback);
    callback(this.status);
    return () => {
      this.statusListeners.delete(callback);
    };
  }

  _setStatus(nextStatus) {
    if (this.status === nextStatus) return;
    this.status = nextStatus;
    for (const listener of this.statusListeners) {
      try {
        listener(nextStatus);
      } catch {
        // Ignore listener errors
      }
    }
  }

  subscribe(eventTypes, handler) {
    const types = Array.isArray(eventTypes) ? eventTypes : [eventTypes];
    for (const type of types) {
      if (!this.listeners.has(type)) {
        this.listeners.set(type, new Set());
      }
      this.listeners.get(type).add(handler);
    }
    return () => {
      for (const type of types) {
        const set = this.listeners.get(type);
        if (set) {
          set.delete(handler);
          if (set.size === 0) {
            this.listeners.delete(type);
          }
        }
      }
    };
  }

  _rememberEventId(eventId) {
    if (!eventId) return true;
    if (this.seenEventSet.has(eventId)) {
      return false;
    }
    if (this.seenEventOrder.length >= MAX_TRACKED_EVENT_IDS) {
      const oldest = this.seenEventOrder.shift();
      if (oldest) this.seenEventSet.delete(oldest);
    }
    this.seenEventOrder.push(eventId);
    this.seenEventSet.add(eventId);
    return true;
  }

  _dispatchEvent(frame) {
    if (!frame || frame.type !== 'event' || !frame.event_type) return;
    if (!this._rememberEventId(frame.event_id)) {
      return;
    }

    const specific = this.listeners.get(frame.event_type);
    const wildcard = this.listeners.get('*');
    const handlers = [
      ...(specific ? Array.from(specific) : []),
      ...(wildcard ? Array.from(wildcard) : []),
    ];
    for (const fn of handlers) {
      try {
        fn(frame);
      } catch {
        // Keep real-time stream healthy even if a component callback fails
      }
    }
  }

  _clearTimers() {
    if (this.reconnectTimer !== null) {
      this.clearTimer(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.heartbeatTimer !== null) {
      this.clearIntervalFn(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  _closeSocketQuietly() {
    const current = this.socket;
    this.socket = null;
    if (!current) return;
    current.onopen = null;
    current.onmessage = null;
    current.onerror = null;
    current.onclose = null;
    try {
      if (current.readyState === 0 || current.readyState === 1) {
        current.close(1000, 'client_disconnect');
      }
    } catch {
      // Ignore socket close error
    }
  }

  connect({ accessToken, venueId }) {
    if (!accessToken || !venueId || !this.WebSocketImpl || !this.fetchTicket || !this.buildUrl) {
      this.disconnect();
      return;
    }

    const tokenChanged = this.accessToken !== accessToken;
    const venueChanged = this.venueId !== venueId;
    this.accessToken = accessToken;
    this.venueId = venueId;
    this.shouldRun = true;

    // Fast in-place venue switch when socket is already open for the same user session
    if (
      !tokenChanged &&
      venueChanged &&
      this.socket &&
      this.socket.readyState === 1
    ) {
      try {
        this.socket.send(JSON.stringify({ type: 'subscribe', venue_id: venueId }));
        return;
      } catch {
        // Fall through to fresh reconnect
      }
    }

    if (!tokenChanged && !venueChanged && this.socket && (this.socket.readyState === 0 || this.socket.readyState === 1)) {
      return;
    }

    this._openConnection();
  }

  setVenueId(nextVenueId) {
    if (!nextVenueId) return;
    this.venueId = nextVenueId;
    if (!this.shouldRun || !this.accessToken) return;
    if (this.socket && this.socket.readyState === 1) {
      try {
        this.socket.send(JSON.stringify({ type: 'subscribe', venue_id: nextVenueId }));
        return;
      } catch {
        // Fall through to reconnect
      }
    }
    this._openConnection();
  }

  async _openConnection() {
    if (!this.shouldRun || !this.accessToken || !this.venueId || !this.WebSocketImpl) {
      return;
    }

    const seq = ++this.connectSequence;
    this._clearTimers();
    this._closeSocketQuietly();

    if (this.reconnectAttempt > 0) {
      this._setStatus('reconnecting');
    }

    let ticketResp;
    try {
      ticketResp = await this.fetchTicket(this.accessToken);
    } catch {
      if (!this.shouldRun || seq !== this.connectSequence) return;
      this._scheduleReconnect();
      return;
    }

    if (!this.shouldRun || seq !== this.connectSequence || !ticketResp?.ticket) {
      return;
    }

    const url = this.buildUrl(ticketResp.ticket, this.venueId);
    let ws;
    try {
      ws = new this.WebSocketImpl(url);
    } catch {
      this._scheduleReconnect();
      return;
    }

    this.socket = ws;

    ws.onopen = () => {
      if (seq !== this.connectSequence || !this.shouldRun) {
        this._closeSocketQuietly();
        return;
      }
      this.reconnectAttempt = 0;
      this._setStatus('live');
      this.heartbeatTimer = this.setIntervalFn(() => {
        if (this.socket && this.socket.readyState === 1) {
          try {
            this.socket.send(JSON.stringify({ type: 'ping' }));
          } catch {
            // Close handler will manage recovery
          }
        }
      }, this.heartbeatMs);
    };

    ws.onmessage = (event) => {
      if (seq !== this.connectSequence) return;
      let parsed;
      try {
        parsed = JSON.parse(event.data);
      } catch {
        return;
      }
      if (parsed?.type === 'event') {
        this._dispatchEvent(parsed);
      }
    };

    ws.onerror = () => {
      // Rely on onclose for cleanup and backoff scheduling
    };

    ws.onclose = () => {
      if (seq !== this.connectSequence) return;
      if (this.heartbeatTimer !== null) {
        this.clearIntervalFn(this.heartbeatTimer);
        this.heartbeatTimer = null;
      }
      this.socket = null;
      if (!this.shouldRun) {
        this._setStatus('polling');
        return;
      }
      this._scheduleReconnect();
    };
  }

  _scheduleReconnect() {
    if (!this.shouldRun) {
      this._setStatus('polling');
      return;
    }
    this._clearTimers();
    const attempt = this.reconnectAttempt;
    this.reconnectAttempt += 1;
    const delay = Math.min(this.maxBackoffMs, this.baseBackoffMs * 2 ** attempt);
    // After 2 failed attempts fall back visually to Periodic updates until socket recovers
    this._setStatus(attempt < 2 ? 'reconnecting' : 'polling');
    this.reconnectTimer = this.setTimer(() => {
      this.reconnectTimer = null;
      if (this.shouldRun) {
        this._openConnection();
      }
    }, delay);
  }

  reconnect() {
    if (!this.accessToken || !this.venueId) return;
    this.shouldRun = true;
    this.reconnectAttempt = 0;
    this._openConnection();
  }

  disconnect() {
    this.shouldRun = false;
    this.connectSequence += 1;
    this.reconnectAttempt = 0;
    this._clearTimers();
    this._closeSocketQuietly();
    this._setStatus('polling');
  }
}
