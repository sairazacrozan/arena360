/**
 * Centralized ARENA360 REST API client.
 * Reads VITE_API_BASE_URL, uses Bearer JWT tokens for protected endpoints,
 * sends HttpOnly refresh cookies only to auth session endpoints, and throws explicit errors.
 */

const REQUEST_TIMEOUT_MS = 20000;

export class ApiClientError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
  }
}

export function getApiBaseUrl() {
  const configured = (import.meta.env?.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');

  if (typeof window === 'undefined') {
    return configured || 'http://127.0.0.1:8000';
  }

  const pageHost = window.location?.hostname || '';
  const isLocalPage = pageHost === 'localhost' || pageHost === '127.0.0.1';
  const isDefaultLocalApi =
    !configured ||
    configured === 'http://127.0.0.1:8000' ||
    configured === 'http://localhost:8000';

  // Route default local dev requests same-origin through Vite's /api proxy so
  // HttpOnly refresh cookies and CSRF cookies stay on the exact browser origin.
  if (import.meta.env?.DEV && isLocalPage && isDefaultLocalApi) {
    return '';
  }

  if (configured) {
    try {
      const parsed = new URL(configured);
      const isLoopbackApi =
        parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1';
      if (isLocalPage && isLoopbackApi && parsed.hostname !== pageHost) {
        parsed.hostname = pageHost;
        return parsed.toString().replace(/\/+$/, '');
      }
    } catch {
      // Preserve configured value as-is if not a full URL
    }
    return configured;
  }

  return `http://${pageHost || '127.0.0.1'}:8000`;
}

async function requestJson(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const headers = {
    Accept: 'application/json',
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    ...(options.csrfToken ? { 'X-CSRF-Token': options.csrfToken } : {}),
    ...(options.idempotencyKey ? { 'Idempotency-Key': options.idempotencyKey } : {}),
  };

  try {
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      method: options.method || 'GET',
      headers,
      cache: 'no-store',
      credentials: options.includeCredentials ? 'include' : 'same-origin',
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      try {
        const errBody = await response.json();
        if (typeof errBody?.detail === 'string') {
          detail = errBody.detail;
        }
      } catch {
        // Fallback to HTTP status text
      }
      throw new ApiClientError(detail, response.status);
    }

    if (response.status === 204) {
      return null;
    }

    return await response.json();
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw new ApiClientError(
        'The server took too long to respond. Please check your connection and try again.',
        408
      );
    }
    if (err instanceof ApiClientError) {
      throw err;
    }
    throw new ApiClientError(
      'Unable to reach the ARENA360 backend service. Please make sure the API server is running.',
      0
    );
  } finally {
    clearTimeout(timer);
  }
}

export const apiClient = {
  // Authentication & Session endpoints
  register(payload) {
    return requestJson('/api/auth/register', {
      method: 'POST',
      body: payload,
      includeCredentials: true,
    });
  },
  login(payload) {
    return requestJson('/api/auth/login', {
      method: 'POST',
      body: payload,
      includeCredentials: true,
    });
  },
  refreshSession(csrfToken) {
    return requestJson('/api/auth/refresh', {
      method: 'POST',
      csrfToken,
      includeCredentials: true,
    });
  },
  logout(csrfToken) {
    return requestJson('/api/auth/logout', {
      method: 'POST',
      csrfToken,
      includeCredentials: true,
    });
  },
  getMe(token) {
    return requestJson('/api/auth/me', { token });
  },
  listDemoAccounts() {
    return requestJson('/api/auth/demo-accounts');
  },

  // Public Venue & Discovery endpoints
  checkHealth() {
    return requestJson('/health');
  },
  listVenues() {
    return requestJson('/api/venues');
  },
  getVenueDetail(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}`);
  },
  getVenueGates(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/gates`);
  },
  getVenueVendors(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/vendors`);
  },
  getVenueDeliveryLocations(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/delivery-locations`);
  },
  getVenueRunners(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/runners`);
  },
  getVendorMenu(vendorId) {
    return requestJson(`/api/vendors/${encodeURIComponent(vendorId)}/menu`);
  },

  // Protected SeatServe Order & Delivery endpoints
  createCheckout(payload, token, idempotencyKey) {
    return requestJson('/api/checkouts', {
      method: 'POST',
      body: payload,
      token,
      idempotencyKey,
    });
  },
  createOrder(payload, token, idempotencyKey) {
    return requestJson('/api/orders', {
      method: 'POST',
      body: payload,
      token,
      idempotencyKey,
    });
  },
  listOrders({ venueId, userId } = {}, token) {
    const params = new URLSearchParams();
    if (venueId) params.set('venue_id', venueId);
    if (userId) params.set('user_id', userId);
    const qs = params.toString();
    return requestJson(`/api/orders${qs ? `?${qs}` : ''}`, { token });
  },
  getOrder(orderId, token) {
    return requestJson(`/api/orders/${encodeURIComponent(orderId)}`, { token });
  },
  cancelOrder(orderId, token) {
    return requestJson(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: 'POST',
      token,
    });
  },
  listVendorOrders(vendorId, statusFilter, token) {
    const qs =
      statusFilter && statusFilter !== 'all'
        ? `?status=${encodeURIComponent(statusFilter)}`
        : '';
    return requestJson(`/api/vendors/${encodeURIComponent(vendorId)}/orders${qs}`, {
      token,
    });
  },
  updateVendorOrderStatus(vendorId, orderId, status, token) {
    return requestJson(
      `/api/vendors/${encodeURIComponent(vendorId)}/orders/${encodeURIComponent(orderId)}/status`,
      {
        method: 'PATCH',
        body: { status },
        token,
      }
    );
  },
  assignRunner(orderId, runnerId, token) {
    return requestJson(`/api/orders/${encodeURIComponent(orderId)}/assign-runner`, {
      method: 'POST',
      body: { runner_id: runnerId },
      token,
    });
  },
  listRunnerDeliveries(runnerId, token) {
    return requestJson(`/api/runners/${encodeURIComponent(runnerId)}/deliveries`, {
      token,
    });
  },
  updateDeliveryStatus(deliveryId, status, token) {
    return requestJson(`/api/deliveries/${encodeURIComponent(deliveryId)}/status`, {
      method: 'PATCH',
      body: { status },
      token,
    });
  },

  // GateFlow endpoints
  getVenueGateFlow(venueId, ticketId = null, token = null) {
    const qs = ticketId ? `?ticket_id=${encodeURIComponent(ticketId)}` : '';
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/gateflow${qs}`, {
      token,
    });
  },
  getGateForecast(venueId, gateId) {
    return requestJson(
      `/api/venues/${encodeURIComponent(venueId)}/gates/${encodeURIComponent(gateId)}/forecast`
    );
  },
  getGateRecommendation(venueId, payload, token = null) {
    return requestJson(
      `/api/venues/${encodeURIComponent(venueId)}/gate-recommendations`,
      {
        method: 'POST',
        body: payload,
        token,
      }
    );
  },
  getCongestionAlerts(venueId, includeResolved = false) {
    const qs = includeResolved ? '?include_resolved=true' : '';
    return requestJson(
      `/api/venues/${encodeURIComponent(venueId)}/congestion-alerts${qs}`
    );
  },
  updateAdminGate(gateId, payload, token) {
    return requestJson(`/api/admin/gates/${encodeURIComponent(gateId)}`, {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  simulateVenueQueues(venueId, payload, token) {
    return requestJson(
      `/api/admin/venues/${encodeURIComponent(venueId)}/simulate-queues`,
      {
        method: 'POST',
        body: payload,
        token,
      }
    );
  },
  acknowledgeCongestionAlert(alertId, token) {
    return requestJson(
      `/api/admin/congestion-alerts/${encodeURIComponent(alertId)}/acknowledge`,
      {
        method: 'POST',
        token,
      }
    );
  },

  // Digital Tickets & Validation endpoints
  listTickets(token, venueId = null) {
    const qs = venueId ? `?venue_id=${encodeURIComponent(venueId)}` : '';
    return requestJson(`/api/tickets${qs}`, { token });
  },
  issueDemoPass(token, venueId, requiresAccessible = false) {
    return requestJson('/api/tickets/demo-pass', {
      method: 'POST',
      body: {
        venue_id: venueId,
        requires_accessible: Boolean(requiresAccessible),
      },
      token,
    });
  },
  getTicket(token, ticketId) {
    return requestJson(`/api/tickets/${encodeURIComponent(ticketId)}`, { token });
  },
  getTicketQr(token, ticketId) {
    return requestJson(`/api/tickets/${encodeURIComponent(ticketId)}/qr`, { token });
  },
  validateTicket(token, payload) {
    return requestJson('/api/tickets/validate', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  listTicketValidations(token, venueId) {
    return requestJson(
      `/api/admin/venues/${encodeURIComponent(venueId)}/ticket-validations`,
      { token }
    );
  },

  // Intelligent Shuttle & Parking endpoints
  getVenueShuttles(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/shuttles`);
  },
  getVenueParking(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/parking`);
  },
  getTransportRecommendations(
    venueId,
    { ticketId = null, requireAccessible = false } = {},
    token = null
  ) {
    const params = new URLSearchParams();
    if (ticketId) params.set('ticket_id', ticketId);
    if (requireAccessible) params.set('require_accessible', 'true');
    const qs = params.toString();
    return requestJson(
      `/api/venues/${encodeURIComponent(venueId)}/transport-recommendations${qs ? `?${qs}` : ''}`,
      { token }
    );
  },
  createShuttleReservation(payload, token, idempotencyKey) {
    return requestJson('/api/shuttle-reservations', {
      method: 'POST',
      body: payload,
      token,
      idempotencyKey,
    });
  },
  listShuttleReservations(venueId = null, token) {
    const qs = venueId ? `?venue_id=${encodeURIComponent(venueId)}` : '';
    return requestJson(`/api/shuttle-reservations${qs}`, { token });
  },
  getShuttleReservation(reservationId, token) {
    return requestJson(
      `/api/shuttle-reservations/${encodeURIComponent(reservationId)}`,
      { token }
    );
  },
  cancelShuttleReservation(reservationId, token) {
    return requestJson(
      `/api/shuttle-reservations/${encodeURIComponent(reservationId)}/cancel`,
      {
        method: 'POST',
        token,
      }
    );
  },
  getAdminTransportOverview(venueId, token) {
    return requestJson(
      `/api/admin/venues/${encodeURIComponent(venueId)}/transport`,
      { token }
    );
  },
  updateAdminShuttle(shuttleId, payload, token) {
    return requestJson(`/api/admin/shuttles/${encodeURIComponent(shuttleId)}`, {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  updateAdminParking(parkingId, payload, token) {
    return requestJson(`/api/admin/parking/${encodeURIComponent(parkingId)}`, {
      method: 'PATCH',
      body: payload,
      token,
    });
  },
  getInfrastructureHealth() {
    return requestJson('/api/health');
  },
  createWebSocketTicket(token) {
    return requestJson('/api/ws/ticket', {
      method: 'POST',
      token,
    });
  },
  getWebSocketUrl(ticket, venueId) {
    const base = getApiBaseUrl();
    const params = new URLSearchParams({ ticket });
    if (venueId) {
      params.set('venue_id', venueId);
    }
    if (!base && typeof window !== 'undefined') {
      const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      return `${wsProto}//${window.location.host}/api/ws?${params.toString()}`;
    }
    const resolvedBase = (base || 'http://127.0.0.1:8000').replace(/^http/i, 'ws');
    return `${resolvedBase}/api/ws?${params.toString()}`;
  },
  buddyChat(payload, token) {
    return requestJson('/api/buddy/chat', {
      method: 'POST',
      body: payload,
      token,
    });
  },
  listBuddyConversations(venueId = null, token) {
    const qs = venueId ? `?venue_id=${encodeURIComponent(venueId)}` : '';
    return requestJson(`/api/buddy/conversations${qs}`, { token });
  },
  getBuddyConversation(conversationId, token) {
    return requestJson(`/api/buddy/conversations/${encodeURIComponent(conversationId)}`, {
      token,
    });
  },
  deleteBuddyConversation(conversationId, token) {
    return requestJson(`/api/buddy/conversations/${encodeURIComponent(conversationId)}`, {
      method: 'DELETE',
      token,
    });
  },
  confirmBuddyAction(actionId, token) {
    return requestJson(`/api/buddy/actions/${encodeURIComponent(actionId)}/confirm`, {
      method: 'POST',
      token,
    });
  },
  cancelBuddyAction(actionId, token) {
    return requestJson(`/api/buddy/actions/${encodeURIComponent(actionId)}/cancel`, {
      method: 'POST',
      token,
    });
  },
  getVenueSecurityPolicy(venueId) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/security-policy`);
  },
  getMyParkingPin(venueId, token) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/parking-pin`, { token });
  },
  saveMyParkingPin(venueId, payload, token) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/parking-pin`, {
      method: 'PUT',
      body: payload,
      token,
    });
  },
  deleteMyParkingPin(venueId, token) {
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/parking-pin`, {
      method: 'DELETE',
      token,
    });
  },
  getVendorMenuManage(vendorId, token) {
    return requestJson(`/api/vendors/${encodeURIComponent(vendorId)}/menu/manage`, { token });
  },
  updateVendorMenuItem(vendorId, itemId, payload, token) {
    return requestJson(
      `/api/vendors/${encodeURIComponent(vendorId)}/menu/${encodeURIComponent(itemId)}`,
      {
        method: 'PATCH',
        body: payload,
        token,
      }
    );
  },
  getAdminTicketThroughput(venueId, token) {
    return requestJson(
      `/api/admin/venues/${encodeURIComponent(venueId)}/ticket-throughput`,
      { token }
    );
  },
};
