/**
 * Milestone 1 API client stub backed by reusable multi-venue fixtures.
 * Milestone 2 will connect these endpoints to FastAPI, Neon PostgreSQL, MongoDB Atlas, Upstash Redis, WebSockets, and Gemini AI.
 */
import { VENUES, getVenueById } from '../data/venuesConfig';

export const apiClient = {
  isDemoMode: true,
  listVenues() {
    return VENUES;
  },
  getVenueSnapshot(venueId) {
    return {
      isDemo: true,
      venue: getVenueById(venueId),
    };
  },
};
