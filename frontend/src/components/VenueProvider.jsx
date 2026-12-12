import { useEffect, useState } from 'react';
import { VENUES, getVenueById } from '../data/venuesConfig';
import { VenueContext } from '../hooks/venueContext';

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

export function VenueProvider({ children }) {
  const [stored] = useState(() => readStoredState());

  const [selectedVenueId, setSelectedVenueId] = useState(
    () => stored?.selectedVenueId || VENUES[0].id
  );
  const selectedVenue = getVenueById(selectedVenueId);

  const [locationByVenue, setLocationByVenue] = useState(
    () =>
      stored?.locationByVenue ||
      Object.fromEntries(VENUES.map((v) => [v.id, v.deliveryLocations[0].id]))
  );
  const [scheduleByVenue, setScheduleByVenue] = useState(
    () =>
      stored?.scheduleByVenue ||
      Object.fromEntries(VENUES.map((v) => [v.id, v.scheduleWindows[0].id]))
  );
  const [cartByVenue, setCartByVenue] = useState(() => stored?.cartByVenue || {});
  const [deliveryNoteByVenue, setDeliveryNoteByVenue] = useState(
    () => stored?.deliveryNoteByVenue || {}
  );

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
      // Ignore storage quota or privacy-mode errors gracefully
    }
  }, [
    selectedVenueId,
    locationByVenue,
    scheduleByVenue,
    cartByVenue,
    deliveryNoteByVenue,
  ]);

  const selectedLocationId =
    locationByVenue[selectedVenue.id] || selectedVenue.deliveryLocations[0].id;
  const selectedLocation =
    selectedVenue.deliveryLocations.find((loc) => loc.id === selectedLocationId) ||
    selectedVenue.deliveryLocations[0];

  const selectedScheduleId =
    scheduleByVenue[selectedVenue.id] || selectedVenue.scheduleWindows[0].id;
  const selectedSchedule =
    selectedVenue.scheduleWindows.find((w) => w.id === selectedScheduleId) ||
    selectedVenue.scheduleWindows[0];

  const cart = cartByVenue[selectedVenue.id] || {};
  const deliveryNote = deliveryNoteByVenue[selectedVenue.id] || '';

  const setSelectedLocationId = (locationId) => {
    setLocationByVenue((prev) => ({ ...prev, [selectedVenue.id]: locationId }));
  };

  const setSelectedScheduleId = (scheduleId) => {
    setScheduleByVenue((prev) => ({ ...prev, [selectedVenue.id]: scheduleId }));
  };

  const setDeliveryNote = (note) => {
    setDeliveryNoteByVenue((prev) => ({ ...prev, [selectedVenue.id]: note }));
  };

  const updateCartItem = (itemId, delta) => {
    setCartByVenue((prev) => {
      const currentVenueCart = prev[selectedVenue.id] || {};
      const nextCount = Math.max(0, (currentVenueCart[itemId] || 0) + delta);
      const updatedVenueCart = { ...currentVenueCart };
      if (nextCount === 0) {
        delete updatedVenueCart[itemId];
      } else {
        updatedVenueCart[itemId] = nextCount;
      }
      return { ...prev, [selectedVenue.id]: updatedVenueCart };
    });
  };

  const clearVenueCart = () => {
    setCartByVenue((prev) => ({ ...prev, [selectedVenue.id]: {} }));
  };

  const cartEntries = Object.entries(cart)
    .map(([id, qty]) => {
      const product = selectedVenue.menuItems.find((item) => item.id === id);
      return product ? { ...product, qty } : null;
    })
    .filter(Boolean);

  const cartTotalCount = cartEntries.reduce((sum, entry) => sum + entry.qty, 0);
  const cartSubtotal = cartEntries.reduce(
    (sum, entry) => sum + entry.price * entry.qty,
    0
  );

  return (
    <VenueContext.Provider
      value={{
        venues: VENUES,
        selectedVenue,
        selectedVenueId,
        setSelectedVenueId,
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
