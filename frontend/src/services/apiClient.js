/**
 * Centralized ARENA360 REST API client.
 * Reads VITE_API_BASE_URL and throws explicit errors on failure (no silent fallback).
 */

const DEFAULT_BASE_URL = 'http://127.0.0.1:8000';
const REQUEST_TIMEOUT_MS = 10000;

export class ApiClientError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
  }
}

export function getApiBaseUrl() {
  const configured = import.meta.env?.VITE_API_BASE_URL;
  return (configured || DEFAULT_BASE_URL).replace(/\/+$/, '');
}

async function requestJson(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const headers = {
    Accept: 'application/json',
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(options.actor
      ? {
          'X-Demo-Role': options.actor.role,
          'X-Demo-Actor-Id': options.actor.actorId,
        }
      : {}),
    ...(options.idempotencyKey ? { 'Idempotency-Key': options.idempotencyKey } : {}),
    ...(options.headers || {}),
  };

  try {
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      method: options.method || 'GET',
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = `Request failed with status ${response.status}.`;
      try {
        const errBody = await response.json();
        if (errBody?.detail) {
          detail = Array.isArray(errBody.detail)
            ? errBody.detail.map((d) => d.msg || String(d)).join(', ')
            : String(errBody.detail);
        }
      } catch {
        // Keep status message
      }
      throw new ApiClientError(detail, response.status);
    }

    return await response.json();
  } catch (err) {
    if (err instanceof ApiClientError) {
      throw err;
    }
    if (err?.name === 'AbortError') {
      throw new ApiClientError('The backend request timed out. Please try again.');
    }
    throw new ApiClientError(
      'Unable to reach the ARENA360 backend service. Please verify the API server is running.'
    );
  } finally {
    clearTimeout(timer);
  }
}

export const apiClient = {
  getHealth() {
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
  createCheckout(payload, actor, idempotencyKey) {
    return requestJson('/api/checkouts', {
      method: 'POST',
      body: payload,
      actor,
      idempotencyKey,
    });
  },
  createOrder(payload, actor, idempotencyKey) {
    return requestJson('/api/orders', {
      method: 'POST',
      body: payload,
      actor,
      idempotencyKey,
    });
  },
  listOrders({ venueId, userId } = {}, actor) {
    const params = new URLSearchParams();
    if (venueId) params.set('venue_id', venueId);
    if (userId) params.set('user_id', userId);
    const qs = params.toString();
    return requestJson(`/api/orders${qs ? `?${qs}` : ''}`, { actor });
  },
  getOrder(orderId, actor) {
    return requestJson(`/api/orders/${encodeURIComponent(orderId)}`, { actor });
  },
  cancelOrder(orderId, actor) {
    return requestJson(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: 'POST',
      actor,
    });
  },
  listVendorOrders(vendorId, statusFilter, actor) {
    const qs = statusFilter && statusFilter !== 'all' ? `?status=${encodeURIComponent(statusFilter)}` : '';
    return requestJson(`/api/vendors/${encodeURIComponent(vendorId)}/orders${qs}`, { actor });
  },
  updateVendorOrderStatus(vendorId, orderId, status, actor) {
    return requestJson(
      `/api/vendors/${encodeURIComponent(vendorId)}/orders/${encodeURIComponent(orderId)}/status`,
      {
        method: 'PATCH',
        body: { status },
        actor,
      }
    );
  },
  assignRunner(orderId, runnerId, actor) {
    return requestJson(`/api/orders/${encodeURIComponent(orderId)}/assign-runner`, {
      method: 'POST',
      body: { runner_id: runnerId },
      actor,
    });
  },
  listRunnerDeliveries(runnerId, actor) {
    return requestJson(`/api/runners/${encodeURIComponent(runnerId)}/deliveries`, { actor });
  },
  updateDeliveryStatus(deliveryId, status, actor) {
    return requestJson(`/api/deliveries/${encodeURIComponent(deliveryId)}/status`, {
      method: 'PATCH',
      body: { status },
      actor,
    });
  },
  getVenueGateFlow(venueId, ticketId = null) {
    const qs = ticketId ? `?ticket_id=${encodeURIComponent(ticketId)}` : '';
    return requestJson(`/api/venues/${encodeURIComponent(venueId)}/gateflow${qs}`);
  },
  getGateForecast(venueId, gateId) {
    return requestJson(
      `/api/venues/${encodeURIComponent(venueId)}/gates/${encodeURIComponent(gateId)}/forecast`
    );
  },
  getGateRecommendation(venueId, payload) {
    return requestJson(
      `/api/venues/${encodeURIComponent(venueId)}/gate-recommendations`,
      {
        method: 'POST',
        body: payload,
      }
    );
  },
  getCongestionAlerts(venueId, includeResolved = false) {
    const qs = includeResolved ? '?include_resolved=true' : '';
    return requestJson(
      `/api/venues/${encodeURIComponent(venueId)}/congestion-alerts${qs}`
    );
  },
  updateAdminGate(gateId, payload, actor) {
    return requestJson(`/api/admin/gates/${encodeURIComponent(gateId)}`, {
      method: 'PATCH',
      body: payload,
      actor,
    });
  },
  simulateVenueQueues(venueId, payload, actor) {
    return requestJson(
      `/api/admin/venues/${encodeURIComponent(venueId)}/simulate-queues`,
      {
        method: 'POST',
        body: payload,
        actor,
      }
    );
  },
  acknowledgeCongestionAlert(alertId, actor) {
    return requestJson(
      `/api/admin/congestion-alerts/${encodeURIComponent(alertId)}/acknowledge`,
      {
        method: 'POST',
        actor,
      }
    );
  },
};
