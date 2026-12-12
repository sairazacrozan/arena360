import { Compass, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import BackendPendingNotice from '../components/BackendPendingNotice';
import PageHeader from '../components/PageHeader';
import TicketCard from '../components/TicketCard';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';

export default function MyTicketsPage() {
  const { selectedVenue } = useVenue();

  return (
    <div className="space-y-6">
      <PageHeader
        title={selectedVenue.terminology.passesTitle}
        subtitle={`Digital passes linked to ${selectedVenue.visitor.name} at ${selectedVenue.name}.`}
        action={
          <Link
            to="/gates"
            className="inline-flex items-center gap-2 rounded-lg border border-[#E3E6E1] bg-white px-3.5 py-2 text-xs font-medium text-[#18221D] hover:bg-[#F2F4F0]"
          >
            <Compass className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
            Check {selectedVenue.terminology.accessNavLabel}
          </Link>
        }
      />

      <div className="rounded-xl border border-[#E3E6E1] bg-white p-4">
        <VenueSelector compact />
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-[#E6D5A7] bg-[#FDF9EC] p-3.5 text-xs text-[#5C4612]">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
        <p>
          <strong>Sample Pass Notice:</strong> {selectedVenue.terminology.passNotice}
        </p>
      </div>

      <div className="space-y-4">
        {selectedVenue.passes.map((pass) => (
          <TicketCard key={pass.id} pass={pass} />
        ))}
      </div>

      <BackendPendingNotice
        title="Wallet sync & pass verification pending (Milestone 2)"
        description="QR/RFID activation, Apple/Google Wallet export, and companion sharing will connect to authenticated FastAPI endpoints in Milestone 2."
      />
    </div>
  );
}
