/**
 * Maps backend API payloads onto the UI venue shape while preserving local image assets
 * and UI-only Milestone 1 schematic/preview visuals. Never supplies fallback domain rows on error.
 */
import foodBaoImg from '../assets/images/food-bao-buns.jpg';
import foodBowlWrapImg from '../assets/images/food-bowl-wrap.jpg';
import foodBurgerFriesImg from '../assets/images/food-burger-fries.jpg';
import foodChurrosAcaiImg from '../assets/images/food-churros-acai.jpg';
import foodCoolersImg from '../assets/images/food-coolers-drinks.jpg';
import foodMezzeImg from '../assets/images/food-mezze-flatbread.jpg';
import { getVenueById } from '../data/venuesConfig';

const FOOD_IMAGES_BY_KEY = {
  'food-bao-buns': foodBaoImg,
  'food-bowl-wrap': foodBowlWrapImg,
  'food-burger-fries': foodBurgerFriesImg,
  'food-churros-acai': foodChurrosAcaiImg,
  'food-coolers-drinks': foodCoolersImg,
  'food-mezze-flatbread': foodMezzeImg,
};

export function mergeBackendVenue({
  venueListItem,
  detail,
  gatesPayload,
  vendorsPayload,
  locationsPayload,
  menusByVendor,
}) {
  const uiTemplate = getVenueById(detail.id);
  const baseVenue = venueListItem || detail;

  const accessPoints = gatesPayload.gates.map((g) => ({
    id: g.id,
    name: g.name,
    shortName: g.short_name,
    zone: g.zone,
    waitMinutes: g.wait_minutes,
    queueDepth: g.queue_length,
    throughputPerMin: g.processing_rate_per_min,
    openCounters: `${g.open_counters} of ${g.total_counters} lanes`,
    status: g.operating_status,
    eligible: g.is_eligible,
    accessible: g.is_accessible,
    closed: g.operating_status === 'Closed',
    restricted: g.operating_status === 'Restricted',
    accessibilityDetail: g.accessibility_detail,
    detail: g.directions,
    recommended: g.id === gatesPayload.recommended_gate_id,
    mapX: g.map_x,
    mapY: g.map_y,
  }));

  const vendors = vendorsPayload.vendors.map((v) => ({
    id: v.id,
    name: v.name,
    specialty: v.specialty,
    area: v.area,
    avgPrepMins: v.avg_prep_mins,
    queueWaitMins: v.queue_wait_mins,
    isOpen: v.is_open,
  }));

  const menuItems = menusByVendor.flatMap((menuResp) =>
    menuResp.items.map((item) => ({
      id: item.id,
      vendorId: item.vendor_id,
      vendorName: menuResp.vendor_name,
      name: item.name,
      category: item.category,
      price: Number(item.price_inr),
      prepTimeMins: item.prep_time_mins,
      dietary: item.dietary_label,
      stockQuantity: item.stock_quantity ?? 40,
      isAvailable: item.is_available !== false,
      image: FOOD_IMAGES_BY_KEY[item.image_key] || foodBowlWrapImg,
      description: item.description,
    }))
  );

  const deliveryLocations = locationsPayload.delivery_locations.map((loc) => ({
    id: loc.id,
    type: loc.location_type,
    typeLabel: loc.type_label,
    label: loc.label,
    shortLabel: loc.short_label,
    runnerNote: loc.runner_note,
    qrCodeRef: loc.qr_code_ref,
  }));

  const passes =
    detail.tickets.length > 0
      ? detail.tickets.map((t) => ({
          id: t.id,
          title: t.title,
          subtitle: t.subtitle,
          venueName: detail.name,
          dateDisplay: t.date_display,
          holderName: t.holder_name,
          tier: t.tier,
          status: t.status,
          locationColumns: t.location_meta
            .split('·')
            .slice(0, 3)
            .map((part, i) => ({
              label: ['Zone', 'Spot', 'Pass'][i] || 'Info',
              value: part.trim(),
            })),
          meta: [`Valid Zone: ${t.valid_zone}`, `Code: ${t.pass_code}`],
          code: t.pass_code,
        }))
      : uiTemplate.passes;

  const shuttles =
    detail.shuttles.length > 0
      ? detail.shuttles.map((s) => ({
          id: s.id,
          routeName: s.route_name,
          departureWindow: s.departure_window,
          bay: s.bay,
          seatsRemaining: s.seats_remaining,
          capacity: s.capacity,
          durationMins: s.duration_mins,
          status: s.status,
        }))
      : uiTemplate.shuttles;

  const parkingZones =
    detail.parking_locations.length > 0
      ? detail.parking_locations.map((p) => ({
          id: p.id,
          zone: p.zone_name,
          bay: p.bay_label,
          walkNote: p.walk_note,
          exitRoute: p.exit_route,
          occupancyPercent: p.occupancy_percent,
          isUserVehicle: p.is_sample_user_pin,
        }))
      : uiTemplate.parkingZones;

  const userPin = parkingZones.find((p) => p.isUserVehicle) || parkingZones[0];

  return {
    ...uiTemplate,
    id: baseVenue.id,
    type: baseVenue.venue_type,
    typeLabel: baseVenue.type_label,
    name: baseVenue.name,
    city: baseVenue.city,
    eventTitle: baseVenue.event_title,
    eventSubtitle: baseVenue.event_subtitle,
    hoursDisplay: baseVenue.hours_display,
    opensAtIst: detail.opens_at_ist || baseVenue.opens_at_ist || '09:00',
    closesAtIst: detail.closes_at_ist || baseVenue.closes_at_ist || '23:30',
    countdownLabel: baseVenue.countdown_label,
    isDemo: detail.is_demo,
    visitor: {
      ...uiTemplate.visitor,
      id: detail.visitor_id || '',
      name: detail.visitor_name,
      tier: detail.visitor_tier,
      parkingPin: userPin ? `${userPin.zone}, ${userPin.bay}` : uiTemplate.visitor.parkingPin,
    },
    runners: (detail.runners || []).map((r) => ({
      id: r.id,
      venueId: r.venue_id,
      displayName: r.display_name,
      status: r.status,
      isDemo: r.is_demo,
    })),
    timeSaved: {
      ...uiTemplate.timeSaved,
      minutesSaved: baseVenue.time_saved_food_mins,
    },
    gateFlow: {
      ...uiTemplate.gateFlow,
      recommendedEntranceId: gatesPayload.recommended_gate_id || uiTemplate.gateFlow.recommendedEntranceId,
      accessibleEntranceId: gatesPayload.accessible_gate_id || uiTemplate.gateFlow.accessibleEntranceId,
      timeSavedMins: baseVenue.time_saved_gate_mins,
    },
    accessPoints,
    vendors,
    menuItems,
    deliveryLocations,
    passes,
    shuttles,
    parkingZones,
  };
}
