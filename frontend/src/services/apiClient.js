/**
 * Centralized ARENA360 REST API client.
 * Reads VITE_API_BASE_URL and throws explicit errors on failure (no silent fallback).
 */

const DEFAULT_BASE_URL = 'http://127.0.0.1:8000';
const REQUEST_TIMEOUT_MS = 8000;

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

async function requestJson(path) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = `Request failed with status ${response.status}.`;
      try {
        const errBody = await response.json();
        if (errBody?.detail) detail = String(errBody.detail);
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
  getVendorMenu(vendorId) {
    return requestJson(`/api/vendors/${encodeURIComponent(vendorId)}/menu`);
  },
};
