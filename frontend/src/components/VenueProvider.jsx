import { useCallback, useEffect, useState } from 'react';
import { VENUES } from '../data/venuesConfig';
import { VenueContext } from '../hooks/venueContext';
import { apiClient } from '../services/apiClient';
import { mergeBackendVenue } from '../services/venueAdapter';

const STORAGE_KEY = 'arena360_visitor_state_v1';

function readStoredState() {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return null;
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function VenueProvider({ children, initialVenuesForTest = null }) {
  const [stored] = useState(() => readStoredState());
  const [venueSummaries, setVenueSummaries] = useState(() =>
    initialVenuesForTest
      ? initialVenuesForTest.map((v) => ({
          id: v.id,
          type: v.type,
          typeLabel: v.typeLabel,
          name: v.name,
          city: v.city,
        }))
      : []
  );
  const [selectedVenueId, setSelectedVenueId] = useState(
    () => stored?.selectedVenueId || VENUES[0].id
  );
  const [activeVenue, setActiveVenue] = useState(() =>
    initialVenuesForTest ? initialVenuesForTest[0] : null
  );
  const [status, setStatus] = useState(() =>
    initialVenuesForTest ? 'ready' : 'loading'
  );
  const [errorMessage, setErrorMessage] = useState('');
  const [reloadNonce, setReloadNonce] = useState(0);

  const [locationByVenue, setLocationByVenue] = useState(
    () => stored?.locationByVenue || {}
  );
  const [scheduleByVenue, setScheduleByVenue] = useState(
    () => stored?.scheduleByVenue || {}
  );
  const [cartByVenue, setCartByVenue] = useState(() => stored?.cartByVenue || {});
  const [deliveryNoteByVenue, setDeliveryNoteByVenue] = useState(
    () => stored?.deliveryNoteByVenue || {}
  );

  const retryLoad = useCallback(() => {
    setReloadNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (initialVenuesForTest) return undefined;

    let cancelled = false;

    async function loadFromBackend() {
      setStatus('loading');
      setErrorMessage('');
      try {
        const list = await apiClient.listVenues();
        if (cancelled) return;
        if (!Array.isArray(list) || list.length === 0) {
          throw new Error('No demonstration venues are seeded in the database yet.');
        }

        const mappedSummaries = list.map((v) => ({
          id: v.id,
          type: v.venue_type,
          typeLabel: v.type_label,
          name: v.name,
          city: v.city,
        }));
        setVenueSummaries(mappedSummaries);

        const targetVenueId = list.some((v) => v.id === selectedVenueId)
          ? selectedVenueId
          : list[0].id;
        if (targetVenueId !== selectedVenueId) {
          setSelectedVenueId(targetVenueId);
        }

        const [detail, gatesPayload, vendorsPayload, locationsPayload] =
          await Promise.all([
            apiClient.getVenueDetail(targetVenueId),
            apiClient.getVenueGates(targetVenueId),
            apiClient.getVenueVendors(targetVenueId),
            apiClient.getVenueDeliveryLocations(targetVenueId),
          ]);

        const menusByVendor = await Promise.all(
          vendorsPayload.vendors.map((vendor) => apiClient.getVendorMenu(vendor.id))
        );

        if (cancelled) return;

        const venueItem = list.find((v) => v.id === targetVenueId);
        const merged = mergeBackendVenue({
          venueListItem: venueItem,
          detail,
          gatesPayload,
          vendorsPayload,
          locationsPayload,
          menusByVendor,
        });

        setActiveVenue(merged);
        setStatus('ready');
      } catch (err) {
        if (cancelled) return;
        setActiveVenue(null);
        setStatus('error');
        setErrorMessage(
          err?.message ||
            'Unable to load venue data from the backend service. Please try again.'
        );
      }
    }

    loadFromBackend();
    return () => {
      cancelled = true;
    };
  }, [selectedVenueId, reloadNonce, initialVenuesForTest]);

  useEffect(() => {
    try {
      if (typeof window === 'undefined' || !window.sessionStorage) return;
      window.sessionStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          selectedVenueId,
          locationByVenue,
          scheduleByVenue,
          cartByVenue,
          deliveryNoteByVenue,
        })
      );
    } catch {
      // Ignore storage errors gracefully
    }
  }, [
    selectedVenueId,
    locationByVenue,
    scheduleByVenue,
    cartByVenue,
    deliveryNoteByVenue,
  ]);

  const fallbackEmptyVenue = activeVenue || VENUES[0];
  const selectedLocationId =
    locationByVenue[selectedVenueId] ||
    fallbackEmptyVenue.deliveryLocations[0]?.id;
  const selectedLocation =
    fallbackEmptyVenue.deliveryLocations.find(
      (loc) => loc.id === selectedLocationId
    ) || fallbackEmptyVenue.deliveryLocations[0];

  const selectedScheduleId =
    scheduleByVenue[selectedVenueId] || fallbackEmptyVenue.scheduleWindows[0]?.id;
  const selectedSchedule =
    fallbackEmptyVenue.scheduleWindows.find(
      (w) => w.id === selectedScheduleId
    ) || fallbackEmptyVenue.scheduleWindows[0];

  const cart = cartByVenue[selectedVenueId] || {};
  const deliveryNote = deliveryNoteByVenue[selectedVenueId] || '';

  const setSelectedLocationId = (locationId) => {
    setLocationByVenue((prev) => ({ ...prev, [selectedVenueId]: locationId }));
  };

  const setSelectedScheduleId = (scheduleId) => {
    setScheduleByVenue((prev) => ({ ...prev, [selectedVenueId]: scheduleId }));
  };

  const setDeliveryNote = (note) => {
    setDeliveryNoteByVenue((prev) => ({ ...prev, [selectedVenueId]: note }));
  };

  const updateCartItem = (itemId, delta) => {
    setCartByVenue((prev) => {
      const currentVenueCart = prev[selectedVenueId] || {};
      const nextCount = Math.max(0, (currentVenueCart[itemId] || 0) + delta);
      const updatedVenueCart = { ...currentVenueCart };
      if (nextCount === 0) {
        delete updatedVenueCart[itemId];
      } else {
        updatedVenueCart[itemId] = nextCount;
      }
      return { ...prev, [selectedVenueId]: updatedVenueCart };
    });
  };

  const clearVenueCart = () => {
    setCartByVenue((prev) => ({ ...prev, [selectedVenueId]: {} }));
  };

  const cartEntries = activeVenue
    ? Object.entries(cart)
        .map(([id, qty]) => {
          const product = activeVenue.menuItems.find((item) => item.id === id);
          return product ? { ...product, qty } : null;
        })
        .filter(Boolean)
    : [];

  const cartTotalCount = cartEntries.reduce((sum, entry) => sum + entry.qty, 0);
  const cartSubtotal = cartEntries.reduce(
    (sum, entry) => sum + entry.price * entry.qty,
    0
  );

  return (
    <VenueContext.Provider
      value={{
        venues: venueSummaries,
        selectedVenue: activeVenue,
        selectedVenueId,
        setSelectedVenueId,
        venueStatus: status,
        venueError: errorMessage,
        retryLoad,
        selectedLocation,
        setSelectedLocationId,
        selectedSchedule,
        setSelectedScheduleId,
        deliveryNote,
        setDeliveryNote,
        cart,
        cartEntries,
        cartTotalCount,
        cartSubtotal,
        updateCartItem,
        clearVenueCart,
      }}
    >
      {children}
    </VenueContext.Provider>
  );
}
