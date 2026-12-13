import assert from 'node:assert/strict';
import test from 'node:test';
import { ArenaRealtimeClient, REALTIME_STATUS_LABELS } from '../src/services/realtimeClient.js';

class MockWebSocket {
  static instances = [];

  constructor(url) {
    this.url = url;
    this.readyState = 0;
    this.sent = [];
    MockWebSocket.instances.push(this);
  }

  send(payload) {
    this.sent.push(JSON.parse(payload));
  }

  close() {
    this.readyState = 3;
    if (this.onclose) {
      this.onclose({ code: 1000 });
    }
  }

  simulateOpen() {
    this.readyState = 1;
    if (this.onopen) {
      this.onopen({});
    }
  }

  simulateMessage(obj) {
    if (this.onmessage) {
      this.onmessage({ data: JSON.stringify(obj) });
    }
  }

  simulateUnexpectedDrop() {
    this.readyState = 3;
    if (this.onclose) {
      this.onclose({ code: 1006 });
    }
  }
}

test('ArenaRealtimeClient deduplicates events, tracks live/reconnecting/polling fallback, and uses exponential backoff', async () => {
  MockWebSocket.instances = [];
  const scheduledDelays = [];
  const timers = [];

  const statuses = [];
  const receivedEvents = [];

  let ticketCount = 0;
  const client = new ArenaRealtimeClient({
    WebSocketImpl: MockWebSocket,
    baseBackoffMs: 100,
    maxBackoffMs: 400,
    heartbeatMs: 5000,
    fetchTicket: async () => {
      ticketCount += 1;
      return { ticket: `tkt-${ticketCount}` };
    },
    buildUrl: (ticket, venueId) => `ws://localhost:5173/api/ws?ticket=${ticket}&venue_id=${venueId}`,
    setTimer: (fn, ms) => {
      scheduledDelays.push(ms);
      timers.push(fn);
      return timers.length;
    },
    clearTimer: () => {},
    setIntervalFn: () => 999,
    clearIntervalFn: () => {},
  });

  client.onStatusChange((s) => statuses.push(s));
  client.subscribe(['order.status_changed'], (ev) => receivedEvents.push(ev));

  assert.equal(client.status, 'polling');
  assert.equal(REALTIME_STATUS_LABELS[client.status], 'Periodic updates');

  client.connect({ accessToken: 'jwt-1', venueId: 'kaveri-arena' });
  await Promise.resolve();
  await Promise.resolve();

  assert.equal(MockWebSocket.instances.length, 1);
  const ws1 = MockWebSocket.instances[0];
  ws1.simulateOpen();
  assert.equal(client.status, 'live');
  assert.equal(REALTIME_STATUS_LABELS[client.status], 'Live updates');

  // Event deduplication by event_id
  ws1.simulateMessage({
    type: 'event',
    event_id: 'evt-dup-1',
    event_type: 'order.status_changed',
    payload: { status: 'preparing' },
  });
  ws1.simulateMessage({
    type: 'event',
    event_id: 'evt-dup-1',
    event_type: 'order.status_changed',
    payload: { status: 'preparing' },
  });
  assert.equal(receivedEvents.length, 1);

  // Venue switch sends live subscribe command without reconnecting
  client.setVenueId('neela-lagoon');
  assert.deepEqual(ws1.sent.at(-1), { type: 'subscribe', venue_id: 'neela-lagoon' });

  // Drop 1 -> reconnecting after 100ms
  ws1.simulateUnexpectedDrop();
  assert.equal(client.status, 'reconnecting');
  assert.equal(REALTIME_STATUS_LABELS[client.status], 'Reconnecting');
  assert.deepEqual(scheduledDelays, [100]);

  // Run reconnect attempt -> connects as ws2, then drops again -> 200ms, drops 3rd -> polling fallback (400ms)
  timers.shift()();
  await Promise.resolve();
  await Promise.resolve();
  const ws2 = MockWebSocket.instances[1];
  ws2.simulateUnexpectedDrop();
  assert.equal(client.status, 'reconnecting');
  assert.deepEqual(scheduledDelays, [100, 200]);

  timers.shift()();
  await Promise.resolve();
  await Promise.resolve();
  const ws3 = MockWebSocket.instances[2];
  ws3.simulateUnexpectedDrop();
  assert.equal(client.status, 'polling');
  assert.deepEqual(scheduledDelays, [100, 200, 400]);

  // Recovery back to live resets backoff to 100ms
  timers.shift()();
  await Promise.resolve();
  await Promise.resolve();
  const ws4 = MockWebSocket.instances[3];
  ws4.simulateOpen();
  assert.equal(client.status, 'live');

  client.disconnect();
  assert.equal(client.status, 'polling');
});
