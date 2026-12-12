import { useState } from 'react';
import { Bot, Info, Send, Sparkles, User } from 'lucide-react';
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
      `Preview mode (${selectedVenue.name}): Live AI replies aren't connected yet. Try one of the suggested questions to see how Arena Buddy helps with food delivery to ${selectedLocation.shortLabel}, entrances, and shuttles.`;

    setThreadsByVenue((prev) => ({
      ...prev,
      [selectedVenue.id]: [
        ...messages,
        { id: `u-${Date.now()}`, sender: 'user', text: trimmed, time: 'Sample reply' },
        { id: `b-${Date.now() + 1}`, sender: 'buddy', text: replyText, time: 'Sample reply' },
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
        subtitle={`Your personal guide for food, quickest entrances, activities, and rides at ${selectedVenue.name}.`}
      />

      <VenueSelector compact />

      <div className="grid gap-6 lg:grid-cols-12">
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
                  Your spot: {selectedLocation.shortLabel} ({selectedLocation.typeLabel})
                </p>
              </div>
            </div>
            <span className="rounded-full border border-[#E3E6E1] bg-[#FAFAF7] px-2.5 py-0.5 text-[11px] font-medium text-[#526059]">
              Sample Preview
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
                Ask Arena Buddy a question
              </label>
              <input
                id="buddy-input"
                type="text"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder={`Ask about ${selectedVenue.name} food, entrances, or shuttles...`}
                className="min-h-[44px] flex-1 rounded-lg border border-[#D8DED9] bg-white px-3.5 py-2 text-sm text-[#18221D] placeholder:text-[#5B6862] focus:border-[#142D25] focus:outline-none"
              />
              <button
                type="submit"
                disabled={!draft.trim()}
                className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold ${
                  !draft.trim()
                    ? 'border border-[#D8DED9] bg-[#F2F4F0] text-[#5B6862] cursor-not-allowed'
                    : 'bg-[#142D25] text-white hover:bg-[#1C3D32] cursor-pointer'
                }`}
              >
                <Send className="h-3.5 w-3.5" strokeWidth={1.75} />
                Send
              </button>
            </div>
          </form>
        </section>

        <aside className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} />
              <h2 className="font-display text-sm font-bold text-[#18221D]">
                Try Asking
              </h2>
            </div>
            <p className="mt-1 text-xs text-[#526059]">
              Tap a question to preview how Arena Buddy helps during your visit.
            </p>
            <div className="mt-3 space-y-2">
              {selectedVenue.buddy.suggestions.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => appendPreviewExchange(prompt)}
                  className="min-h-[44px] w-full rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5 text-left text-xs font-medium text-[#18221D] transition-colors hover:border-[#142D25] hover:bg-[#F2F4F0] cursor-pointer"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-xs text-[#526059]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} />
            <p>
              Preview mode: Arena Buddy uses sample answers here. Live AI assistance isn&apos;t connected yet.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
