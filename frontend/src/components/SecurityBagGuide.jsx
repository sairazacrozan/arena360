import { useEffect, useState } from 'react';
import {
  Ban,
  Briefcase,
  CheckCircle2,
  CheckSquare,
  ChevronDown,
  ChevronUp,
  Info,
  RotateCcw,
  ShieldCheck,
  Smartphone,
  Square,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  DEMO_SECURITY_POLICY_NOTICE,
  getChecklistStorageKey,
  SECURITY_POLICIES_BY_VENUE,
} from '../data/securityPolicies';
import { apiClient } from '../services/apiClient';

function loadChecklistForVenue(venueId) {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return {};
    const raw = window.localStorage.getItem(getChecklistStorageKey(venueId));
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

export default function SecurityBagGuide({ venueId, venueName, compact = false }) {
  const fallbackPolicy = SECURITY_POLICIES_BY_VENUE[venueId] || SECURITY_POLICIES_BY_VENUE['kaveri-arena'];
  const [policyByVenue, setPolicyByVenue] = useState({});
  const [checkedByVenue, setCheckedByVenue] = useState(() => ({
    [venueId]: loadChecklistForVenue(venueId),
  }));
  const [expanded, setExpanded] = useState(!compact);

  useEffect(() => {
    let cancelled = false;
    apiClient
      .getVenueSecurityPolicy(venueId)
      .then((resp) => {
        if (!cancelled && resp?.venue_id === venueId) {
          setPolicyByVenue((prev) => ({ ...prev, [venueId]: resp }));
        }
      })
      .catch(() => {
        // Fallback fixture matches backend policy cleanly when offline
      });
    return () => {
      cancelled = true;
    };
  }, [venueId]);

  const policy = policyByVenue[venueId] || fallbackPolicy;
  const checkedMap = checkedByVenue[venueId] ?? loadChecklistForVenue(venueId);
  const checklistItems = policy.checklist_items || [];
  const completedCount = checklistItems.filter((item) => Boolean(checkedMap[item.id])).length;

  const toggleItem = (itemId) => {
    setCheckedByVenue((prev) => {
      const current = prev[venueId] ?? loadChecklistForVenue(venueId);
      const nextVenueMap = { ...current, [itemId]: !current[itemId] };
      try {
        window.localStorage.setItem(getChecklistStorageKey(venueId), JSON.stringify(nextVenueMap));
      } catch {
        // Ignore storage quota issues cleanly
      }
      return { ...prev, [venueId]: nextVenueMap };
    });
  };

  const resetChecklist = () => {
    setCheckedByVenue((prev) => ({ ...prev, [venueId]: {} }));
    try {
      window.localStorage.removeItem(getChecklistStorageKey(venueId));
    } catch {
      // Ignore storage quota issues cleanly
    }
  };

  return (
    <section
      aria-label={`Pre-entry security and bag guide for ${venueName || policy.venue_name}`}
      className="rounded-xl border border-[#E3E6E1] bg-white p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F1FCE0] text-[#142D25]">
            <ShieldCheck className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-base font-bold text-[#18221D]">
                {policy.policy_title}
              </h2>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  policy.clear_bag_required
                    ? 'border border-[#D5B263] bg-[#FFF8E6] text-[#6B4E08]'
                    : 'border border-[#C9DEC3] bg-[#F1FCE0] text-[#142D25]'
                }`}
              >
                {policy.clear_bag_required ? 'Clear-Bag Lane Policy' : 'Standard Bag Screening'}
              </span>
              <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[11px] font-medium text-[#526059]">
                Demo Policy
              </span>
            </div>
            <p className="mt-1 text-xs text-[#46534D]">{policy.bag_size_limit}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3 py-1.5 text-xs font-semibold text-[#142D25]">
            Checklist: {completedCount}/{checklistItems.length} ready
          </span>
          {compact ? (
            <button
              type="button"
              onClick={() => setExpanded((prev) => !prev)}
              aria-expanded={expanded}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg border border-[#D8DED9] bg-white px-3.5 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#FAFAF7] cursor-pointer"
            >
              {expanded ? (
                <>
                  Hide checklist
                  <ChevronUp className="h-4 w-4" aria-hidden="true" />
                </>
              ) : (
                <>
                  Open pre-entry guide
                  <ChevronDown className="h-4 w-4" aria-hidden="true" />
                </>
              )}
            </button>
          ) : null}
        </div>
      </div>

      {expanded ? (
        <div className="mt-5 space-y-5">
          <div className="grid gap-4 lg:grid-cols-12">
            {/* Bag & Screening Rules */}
            <div className="space-y-4 lg:col-span-7">
              <div className="rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-4">
                <div className="flex items-start gap-2.5">
                  <Briefcase className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" aria-hidden="true" />
                  <div className="text-xs text-[#35433D]">
                    <p className="font-semibold text-[#18221D]">Bag Size &amp; Clear-Bag Guidance</p>
                    <p className="mt-1">{policy.bag_size_limit}</p>
                    <p className="mt-1 text-[#46534D]">{policy.clear_bag_note}</p>
                  </div>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-[#C9DEC3] bg-[#F8FCF6] p-4">
                  <h3 className="flex items-center gap-1.5 text-xs font-bold text-[#142D25]">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    Permitted Items
                  </h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-[#35433D]">
                    {(policy.permitted_items || []).map((item) => (
                      <li key={item} className="flex items-start gap-1.5">
                        <span aria-hidden="true" className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#142D25]" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg border border-[#E8C5BA] bg-[#FDF7F5] p-4">
                  <h3 className="flex items-center gap-1.5 text-xs font-bold text-[#7A2A18]">
                    <Ban className="h-4 w-4" aria-hidden="true" />
                    Prohibited Items
                  </h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-[#5E281B]">
                    {(policy.prohibited_items || []).map((item) => (
                      <li key={item} className="flex items-start gap-1.5">
                        <span aria-hidden="true" className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#7A2A18]" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-[#E3E6E1] bg-white p-4">
                  <h3 className="text-xs font-bold text-[#18221D]">Security Screening Steps</h3>
                  <ol className="mt-2 space-y-1.5 text-xs text-[#46534D]">
                    {(policy.screening_steps || []).map((stepText, idx) => (
                      <li key={stepText}>
                        <strong className="text-[#142D25]">{idx + 1}.</strong> {stepText}
                      </li>
                    ))}
                  </ol>
                </div>

                <div className="rounded-lg border border-[#E3E6E1] bg-white p-4">
                  <h3 className="flex items-center gap-1.5 text-xs font-bold text-[#18221D]">
                    <Smartphone className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
                    Digital Ticket Readiness
                  </h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-[#46534D]">
                    {(policy.digital_ticket_readiness || []).map((tip) => (
                      <li key={tip}>• {tip}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>

            {/* Interactive Pre-Entry Checklist */}
            <div className="flex flex-col justify-between rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-4 lg:col-span-5">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <h3 className="font-display text-sm font-bold text-[#18221D]">
                      Pre-Entry Checklist · {policy.venue_name}
                    </h3>
                    <p className="mt-0.5 text-xs text-[#526059]">
                      Saved locally in this browser separately per venue
                    </p>
                  </div>
                  {completedCount > 0 ? (
                    <button
                      type="button"
                      onClick={resetChecklist}
                      className="inline-flex min-h-[36px] items-center gap-1 rounded-lg border border-[#D8DED9] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#46534D] hover:bg-[#F2F4F0] cursor-pointer"
                    >
                      <RotateCcw className="h-3 w-3" aria-hidden="true" />
                      Reset
                    </button>
                  ) : null}
                </div>

                <ul className="mt-3 space-y-2">
                  {checklistItems.map((item) => {
                    const checked = Boolean(checkedMap[item.id]);
                    return (
                      <li key={item.id}>
                        <button
                          type="button"
                          role="checkbox"
                          aria-checked={checked}
                          onClick={() => toggleItem(item.id)}
                          className={`flex min-h-[44px] w-full items-start gap-2.5 rounded-lg border p-3 text-left text-xs transition-colors cursor-pointer ${
                            checked
                              ? 'border-[#142D25] bg-[#F1FCE0] text-[#142D25]'
                              : 'border-[#E3E6E1] bg-white text-[#18221D] hover:bg-[#F2F4F0]'
                          }`}
                        >
                          {checked ? (
                            <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" aria-hidden="true" />
                          ) : (
                            <Square className="mt-0.5 h-4 w-4 shrink-0 text-[#526059]" aria-hidden="true" />
                          )}
                          <span className={checked ? 'font-semibold' : 'font-medium'}>
                            {item.label}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#E3E6E1] pt-3">
                <Link
                  to="/tickets"
                  className="text-xs font-semibold text-[#142D25] underline-offset-2 hover:underline"
                >
                  Open My Passes
                </Link>
                {compact ? (
                  <Link
                    to="/gates"
                    className="text-xs font-semibold text-[#142D25] underline-offset-2 hover:underline"
                  >
                    Go to Entrances →
                  </Link>
                ) : null}
              </div>
            </div>
          </div>

          <div className="flex items-start gap-2 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5 text-[11px] text-[#526059]">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#142D25]" aria-hidden="true" />
            <span>{policy.notice || DEMO_SECURITY_POLICY_NOTICE}</span>
          </div>
        </div>
      ) : null}
    </section>
  );
}
