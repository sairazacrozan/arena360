import { useState } from 'react';
import { VENUES, getVenueById } from '../data/venuesConfig';
import { VenueContext } from '../hooks/venueContext';

export function VenueProvider({ children }) {
  const [selectedVenueId, setSelectedVenueId] = useState(VENUES[0].id);
  const selectedVenue = getVenueById(selectedVenueId);

  const [locationByVenue, setLocationByVenue] = useState(() =>
    Object.fromEntries(VENUES.map((v) => [v.id, v.deliveryLocations[0].id]))
  );
  const [scheduleByVenue, setScheduleByVenue] = useState(() =>
    Object.fromEntries(VENUES.map((v) => [v.id, v.scheduleWindows[0].id]))
  );
  const [cartByVenue, setCartByVenue] = useState({});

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

  const setSelectedLocationId = (locationId) => {
    setLocationByVenue((prev) => ({ ...prev, [selectedVenue.id]: locationId }));
  };

  const setSelectedScheduleId = (scheduleId) => {
    setScheduleByVenue((prev) => ({ ...prev, [selectedVenue.id]: scheduleId }));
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
        cart,
        cartEntries,
        cartTotalCount,
        cartSubtotal,
        updateCartItem,
      }}
    >
      {children}
    </VenueContext.Provider>
  );
}
