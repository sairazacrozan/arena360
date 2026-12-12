import { useState } from 'react';
import { Bus, Car, Clock, Info, MapPin, Navigation } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusPill from '../components/StatusPill';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';

export default function ShuttleParkingPage() {
  const { selectedVenue } = useVenue();
  const [selectedByVenue, setSelectedByVenue] = useState({});

  const selectedShuttleId =
    selectedByVenue[selectedVenue.id] || selectedVenue.shuttles[0].id;
  const selectedShuttle =
    selectedVenue.shuttles.find((s) => s.id === selectedShuttleId) ||
    selectedVenue.shuttles[0];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Shuttle & Parking"
        subtitle={`Return shuttles and saved parking details for ${selectedVenue.name}.`}
      />

      <VenueSelector compact />

      <section className="rounded-xl border border-[#142D25] bg-[#142D25] p-5 text-white">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#B9F34D]">
              <Car className="h-4 w-4" strokeWidth={1.75} />
              Saved Parking Spot (Sample)
            </div>
            <h2 className="font-display text-xl font-bold">
              {selectedVenue.visitor.parkingPin}
            </h2>
            <p className="text-xs text-[#DCE6E1]">
              Vehicle: {selectedVenue.visitor.vehiclePlate} · {selectedVenue.parkingZones[0].walkNote}
            </p>
          </div>
          <div className="rounded-lg border border-[#25473C] bg-[#19382E] px-4 py-3 text-xs text-[#DCE6E1]">
            <p className="font-semibold text-white">Recommended Exit</p>
            <p className="mt-0.5">{selectedVenue.parkingZones[0].exitRoute}</p>
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-bold text-[#18221D]">
              Shuttles
            </h2>
            <span className="text-xs text-[#526059]">Choose a route to inspect</span>
          </div>

          <div className="space-y-3">
            {selectedVenue.shuttles.map((shuttle) => {
              const isSelected = shuttle.id === selectedShuttle.id;
              return (
                <button
                  key={shuttle.id}
                  type="button"
                  onClick={() =>
                    setSelectedByVenue((prev) => ({
                      ...prev,
                      [selectedVenue.id]: shuttle.id,
                    }))
                  }
                  className={`w-full rounded-xl border p-4 text-left transition-colors cursor-pointer ${
                    isSelected
                      ? 'border-[#142D25] bg-white ring-1 ring-[#142D25]/15'
                      : 'border-[#E3E6E1] bg-white hover:bg-[#FAFAF7]'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#F2F4F0] text-[#142D25]">
                        <Bus className="h-4 w-4" strokeWidth={1.75} />
                      </div>
                      <div>
                        <h3 className="font-display text-base font-bold text-[#18221D]">
                          {shuttle.routeName}
                        </h3>
                        <p className="text-xs text-[#526059]">{shuttle.bay}</p>
                      </div>
                    </div>
                    <StatusPill
                      label={shuttle.status}
                      tone={shuttle.status === 'Filling Fast' ? 'moderate' : 'optimal'}
                    />
                  </div>

                  <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-[#526059]">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5" strokeWidth={1.75} />
                      {shuttle.departureWindow}
                    </span>
                    <span>Ride: ~{shuttle.durationMins} mins</span>
                    <span>
                      <strong className="font-semibold text-[#18221D]">
                        {shuttle.seatsRemaining}
                      </strong>{' '}
                      of {shuttle.capacity} seats left
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="rounded-xl border border-[#E3E6E1] bg-white p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-xs text-[#526059]">Selected Route</p>
                <p className="font-display text-sm font-bold text-[#18221D]">
                  {selectedShuttle.routeName} · {selectedShuttle.departureWindow}
                </p>
              </div>
              <button
                type="button"
                disabled
                title="Live seat reservation is turned off in preview mode"
                className="rounded-lg border border-[#D8DED9] bg-[#F2F4F0] px-4 py-2 text-xs font-semibold text-[#526059] cursor-not-allowed"
              >
                Reserve Seat (Unavailable in Preview)
              </button>
            </div>
          </div>
        </section>

        <section className="space-y-4 lg:col-span-5">
          <h2 className="font-display text-lg font-bold text-[#18221D]">
            Parking Areas
          </h2>

          <div className="space-y-3">
            {selectedVenue.parkingZones.map((zone) => (
              <div
                key={zone.id}
                className={`rounded-xl border bg-white p-4 ${
                  zone.isUserVehicle ? 'border-[#142D25]' : 'border-[#E3E6E1]'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-display text-sm font-bold text-[#18221D]">
                        {zone.zone}
                      </h3>
                      {zone.isUserVehicle ? (
                        <span className="rounded-full bg-[#B9F34D] px-2 py-0.5 text-[10px] font-bold text-[#142D25]">
                          Your Spot
                        </span>
                      ) : null}
                    </div>
                    <p className="mt-0.5 text-xs text-[#526059]">{zone.bay}</p>
                  </div>
                  <span className="text-xs font-semibold text-[#18221D]">
                    {zone.occupancyPercent}% full
                  </span>
                </div>

                <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-[#526059]">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5" strokeWidth={1.75} />
                    {zone.walkNote}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Navigation className="h-3.5 w-3.5" strokeWidth={1.75} />
                    {zone.exitRoute}
                  </span>
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-xs text-[#526059]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} />
            <p>
              Preview mode: Shuttle bookings and live parking bay updates are not connected in this demo.
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
