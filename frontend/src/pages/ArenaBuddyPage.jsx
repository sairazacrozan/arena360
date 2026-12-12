import { useState } from 'react';
import { Bot, Send, Sparkles, User } from 'lucide-react';
import BackendPendingNotice from '../components/BackendPendingNotice';
import PageHeader from '../components/PageHeader';
import VenueSelector from '../components/VenueSelector';
import { useVenue } from '../hooks/useVenue';

export default function ArenaBuddyPage() {
  const { selectedVenue, selectedLocation } = useVenue();
  const [threadsByVenue, setThreadsByVenue] = useState({});
  const [draft, setDraft] = useState('');

  const messages = threadsByVenue[selectedVenue.id] || [
    {
      id: `${selectedVenue.id}-welcome`,
      sender: 'buddy',
      text: selectedVenue.buddy.welcomeText,
      time: 'Preview',
    },
  ];

  const appendPreviewExchange = (questionText) => {
    const trimmed = questionText.trim();
    if (!trimmed) return;

    const canned = selectedVenue.buddy.cannedReplies[trimmed];
    const replyText =
      canned ||
      `Milestone 1 UI Preview (${selectedVenue.name}): Live Gemini AI responses are not connected yet. Try a sample question for food delivery to ${selectedLocation.shortLabel}, attraction/gate queues, or shuttles.`;

    setThreadsByVenue((prev) => ({
      ...prev,
      [selectedVenue.id]: [
        ...messages,
        { id: `u-${Date.now()}`, sender: 'user', text: trimmed, time: 'Demo preview' },
        { id: `b-${Date.now() + 1}`, sender: 'buddy', text: replyText, time: 'Demo preview' },
      ],
    }));
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!draft.trim()) return;
    appendPreviewExchange(draft);
    setDraft('');
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Arena Buddy"
        subtitle={`Personal venue assistant for food, activities, queues, and transit at ${selectedVenue.name}.`}
      />

      <div className="rounded-xl border border-[#E3E6E1] bg-white p-4">
        <VenueSelector compact />
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Conversation Panel */}
        <section className="flex flex-col rounded-xl border border-[#E3E6E1] bg-white lg:col-span-8">
          <div className="flex items-center justify-between border-b border-[#E3E6E1] px-5 py-3.5">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
                <Bot className="h-4 w-4" strokeWidth={1.75} />
              </div>
              <div>
                <h2 className="font-display text-sm font-bold text-[#18221D]">
                  Arena Buddy · {selectedVenue.name}
                </h2>
                <p className="text-[11px] text-[#526059]">
                  Active spot: {selectedLocation.shortLabel} ({selectedLocation.typeLabel})
                </p>
              </div>
            </div>
            <span className="rounded border border-[#E3E6E1] bg-[#FAFAF7] px-2 py-0.5 text-[11px] font-medium text-[#526059]">
              Offline Preview
            </span>
          </div>

          <div className="flex-1 space-y-4 p-5">
            {messages.map((msg) => {
              const isBuddy = msg.sender === 'buddy';
              return (
                <div
                  key={msg.id}
                  className={`flex items-start gap-3 ${isBuddy ? '' : 'flex-row-reverse'}`}
                >
                  <div
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                      isBuddy
                        ? 'bg-[#142D25] text-[#B9F34D]'
                        : 'border border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D]'
                    }`}
                  >
                    {isBuddy ? (
                      <Bot className="h-4 w-4" strokeWidth={1.75} />
                    ) : (
                      <User className="h-4 w-4" strokeWidth={1.75} />
                    )}
                  </div>
                  <div
                    className={`max-w-[82%] rounded-xl px-4 py-3 text-sm leading-relaxed ${
                      isBuddy
                        ? 'border border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D]'
                        : 'bg-[#142D25] text-white'
                    }`}
                  >
                    <p>{msg.text}</p>
                    <span
                      className={`mt-1.5 block text-[10px] ${
                        isBuddy ? 'text-[#526059]' : 'text-[#C6D5CE]'
                      }`}
                    >
                      {msg.time}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          <form
            onSubmit={handleSubmit}
            className="border-t border-[#E3E6E1] bg-[#FAFAF7] p-4"
          >
            <div className="flex gap-2">
              <label htmlFor="buddy-input" className="sr-only">
                Ask Arena Buddy about food, activities, queues, or transport
              </label>
              <input
                id="buddy-input"
                type="text"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder={`Ask about ${selectedVenue.name} food, queues, or shuttles...`}
                className="flex-1 rounded-lg border border-[#D8DED9] bg-white px-3.5 py-2 text-sm text-[#18221D] placeholder:text-[#76847D] focus:border-[#142D25] focus:outline-none"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#142D25] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1C3D32] cursor-pointer"
              >
                <Send className="h-3.5 w-3.5" strokeWidth={1.75} />
                Preview
              </button>
            </div>
          </form>
        </section>

        {/* Suggested Prompts */}
        <aside className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h2 className="font-display text-sm font-bold text-[#18221D]">
                Suggested Questions
              </h2>
            </div>
            <p className="mt-1 text-xs text-[#526059]">
              Covers SeatServe food, queues, activities, and transit for {selectedVenue.typeLabel.toLowerCase()} visitors.
            </p>
            <div className="mt-3 space-y-2">
              {selectedVenue.buddy.suggestions.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => appendPreviewExchange(prompt)}
                  className="w-full rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3 py-2 text-left text-xs font-medium text-[#18221D] transition-colors hover:border-[#142D25] hover:bg-[#F2F4F0] cursor-pointer"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          <BackendPendingNotice
            title="Gemini AI orchestration pending (Milestone 2)"
            description="In Milestone 2, Arena Buddy will combine FastAPI + Gemini AI with live SeatServe order status, queue times, and transit schedules."
          />
        </aside>
      </div>
    </div>
  );
}
