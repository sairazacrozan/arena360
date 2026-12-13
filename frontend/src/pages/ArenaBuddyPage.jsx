import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Accessibility,
  AlertTriangle,
  Bot,
  History,
  Info,
  MessageSquarePlus,
  RotateCcw,
  Send,
  Sparkles,
  Trash2,
  User,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { BuddyPendingActionCard, BuddyRecommendationCard } from '../components/BuddyCards';
import BuddyMarkdown from '../components/BuddyMarkdown';
import PageHeader from '../components/PageHeader';
import VenueSelector from '../components/VenueSelector';
import { useAuth } from '../hooks/useAuth';
import { useVenue } from '../hooks/useVenue';
import { apiClient } from '../services/apiClient';

const ACTIVE_CONV_STORAGE_KEY = 'arena360_buddy_active_conv_v1';

function buildStarterPrompts(venueType) {
  const spotLabel =
    venueType === 'waterpark' || venueType === 'resort'
      ? 'cabana or lounger'
      : venueType === 'amusement_park'
        ? 'table or zone'
        : 'seat or lounge';

  return [
    'Which entrance has the shortest waiting time?',
    'Find me vegetarian food under ₹300.',
    'Where is my food order?',
    'Find a shuttle with two available seats.',
    'Plan my visit with minimum waiting time.',
    'Which entrance is wheelchair accessible?',
    'What bag size is allowed inside?',
    'Where did I park my car?',
    'Check concession item availability.',
    `Can I get food delivered to my ${spotLabel}?`,
  ];
}

function getProgressMessageForQuery(text) {
  const lower = String(text || '').toLowerCase();
  if (lower.includes('bag') || lower.includes('prohibited') || lower.includes('security')) {
    return 'Checking demonstration pre-entry bag & security rules...';
  }
  if (lower.includes('car') || lower.includes('pin')) {
    return 'Checking your saved parking pin for this venue...';
  }
  if (lower.includes('food') || lower.includes('veg') || lower.includes('menu') || lower.includes('order') || lower.includes('stock')) {
    return 'Looking through venue menus and live stock...';
  }
  if (lower.includes('gate') || lower.includes('entrance') || lower.includes('wait') || lower.includes('accessible')) {
    return 'Checking available entrances and queue estimates...';
  }
  if (lower.includes('shuttle') || lower.includes('park')) {
    return 'Checking shuttle seats and parking availability...';
  }
  return 'Checking live venue details with Arena Buddy...';
}

function getStorageKey(userId, venueId) {
  return `${ACTIVE_CONV_STORAGE_KEY}:${userId}:${venueId}`;
}

export default function ArenaBuddyPage() {
  const { user, accessToken, isAuthenticated, authStatus, handleUnauthorized } = useAuth();
  const { selectedVenue, selectedLocation } = useVenue();

  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [customFollowupsByVenue, setCustomFollowupsByVenue] = useState({});

  const [draft, setDraft] = useState('');
  const [requireAccessible, setRequireAccessible] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [progressText, setProgressText] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [lastFailedPrompt, setLastFailedPrompt] = useState('');
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [busyActionId, setBusyActionId] = useState('');
  const [actionOutcomes, setActionOutcomes] = useState({});
  const [actionError, setActionError] = useState('');

  const messagesEndRef = useRef(null);
  const venueId = selectedVenue.id;
  const userId = user?.id || null;

  const welcomeMessage = useMemo(
    () => ({
      id: `${venueId}-welcome`,
      role: 'assistant',
      text: `Hi! I'm Arena Buddy for **${selectedVenue.name}** (${selectedVenue.typeLabel}). Ask me for food under your budget, the shortest eligible entrance, accessible routes, shuttles, parking, or a full visit plan.`,
      provider_mode: 'gemini',
      data_freshness: `Current delivery spot: ${selectedLocation.shortLabel} (${selectedLocation.typeLabel})`,
      cards: [],
      tool_executions: [],
    }),
    [venueId, selectedVenue.name, selectedVenue.typeLabel, selectedLocation.shortLabel, selectedLocation.typeLabel]
  );

  const suggestedFollowups = useMemo(
    () => customFollowupsByVenue[venueId] || buildStarterPrompts(selectedVenue.type),
    [customFollowupsByVenue, venueId, selectedVenue.type]
  );

  const loadConversationsAndActive = useCallback(
    async ({ restoreSaved = true } = {}) => {
      if (!isAuthenticated || !accessToken || !userId) {
        setConversations([]);
        setActiveConversationId(null);
        setMessages([]);
        return;
      }
      setLoadingHistory(true);
      try {
        const list = await apiClient.listBuddyConversations(venueId, accessToken);
        const rows = Array.isArray(list) ? list : [];
        setConversations(rows);

        if (restoreSaved) {
          let savedId = null;
          try {
            savedId = window.sessionStorage.getItem(getStorageKey(userId, venueId));
          } catch {
            savedId = null;
          }
          const targetId =
            (savedId && rows.some((r) => r.conversation_id === savedId) && savedId) ||
            rows[0]?.conversation_id ||
            null;

          if (targetId) {
            const detail = await apiClient.getBuddyConversation(targetId, accessToken);
            setActiveConversationId(detail.conversation_id);
            setMessages(detail.messages || []);
          } else {
            setActiveConversationId(null);
            setMessages([]);
          }
        }
      } catch (err) {
        if (err?.status === 401) {
          handleUnauthorized();
          return;
        }
      } finally {
        setLoadingHistory(false);
      }
    },
    [isAuthenticated, accessToken, userId, venueId, handleUnauthorized]
  );

  useEffect(() => {
    const t = window.setTimeout(() => {
      setErrorMessage('');
      setActionError('');
      setLastFailedPrompt('');
      loadConversationsAndActive({ restoreSaved: true });
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadConversationsAndActive]);

  useEffect(() => {
    if (!userId || !venueId) return;
    try {
      const key = getStorageKey(userId, venueId);
      if (activeConversationId) {
        window.sessionStorage.setItem(key, activeConversationId);
      } else {
        window.sessionStorage.removeItem(key);
      }
    } catch {
      // ignore storage quota errors
    }
  }, [userId, venueId, activeConversationId]);

  useEffect(() => {
    if (messages.length === 0 && !isSending) return;
    const reducedMotion =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    messagesEndRef.current?.scrollIntoView({
      behavior: reducedMotion ? 'auto' : 'smooth',
      block: 'end',
    });
  }, [messages.length, isSending]);

  const handleSelectConversation = async (convId) => {
    if (!accessToken || isSending) return;
    setErrorMessage('');
    setActionError('');
    try {
      const detail = await apiClient.getBuddyConversation(convId, accessToken);
      setActiveConversationId(detail.conversation_id);
      setMessages(detail.messages || []);
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Could not load that conversation.');
    }
  };

  const handleNewConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setErrorMessage('');
    setActionError('');
    setLastFailedPrompt('');
    if (userId && venueId) {
      try {
        window.sessionStorage.removeItem(getStorageKey(userId, venueId));
      } catch {
        // ignore
      }
    }
  };

  const handleDeleteConversation = async (convId) => {
    if (!accessToken) return;
    try {
      await apiClient.deleteBuddyConversation(convId, accessToken);
      if (activeConversationId === convId) {
        handleNewConversation();
      }
      await loadConversationsAndActive({ restoreSaved: false });
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setErrorMessage(err?.message || 'Unable to delete conversation right now.');
    }
  };

  const sendMessage = async (textToSend) => {
    const trimmed = String(textToSend || '').trim();
    if (!trimmed || !isAuthenticated || !accessToken || isSending) return;

    const optimisticUser = {
      id: `local-u-${Date.now()}`,
      role: 'user',
      text: trimmed,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setDraft('');
    setErrorMessage('');
    setActionError('');
    setLastFailedPrompt('');
    setIsSending(true);
    setProgressText(getProgressMessageForQuery(trimmed));

    try {
      const resp = await apiClient.buddyChat(
        {
          venue_id: venueId,
          message: trimmed,
          conversation_id: activeConversationId,
          delivery_location_id: selectedLocation?.id || null,
          require_accessible: requireAccessible,
        },
        accessToken
      );
      setActiveConversationId(resp.conversation_id);
      const assistantMsg = {
        id: `local-a-${Date.now()}`,
        role: 'assistant',
        text: resp.assistant_message,
        provider_mode: resp.provider_mode,
        model_used: resp.model_used,
        provider_notice: resp.provider_notice,
        data_freshness: resp.data_freshness,
        tool_executions: resp.tool_executions || [],
        cards: resp.cards || [],
        pending_action: resp.pending_action || null,
        created_at: resp.created_at,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      if (Array.isArray(resp.suggested_followups) && resp.suggested_followups.length > 0) {
        setCustomFollowupsByVenue((prev) => ({
          ...prev,
          [venueId]: resp.suggested_followups,
        }));
      }
      const list = await apiClient.listBuddyConversations(venueId, accessToken);
      setConversations(Array.isArray(list) ? list : []);
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUser.id));
      setLastFailedPrompt(trimmed);
      setErrorMessage(
        err?.message || 'Arena Buddy could not reach the server. Please try again.'
      );
    } finally {
      setIsSending(false);
      setProgressText('');
    }
  };

  const handleConfirmAction = async (actionId) => {
    if (!accessToken || busyActionId) return;
    setBusyActionId(actionId);
    setActionError('');
    try {
      const res = await apiClient.confirmBuddyAction(actionId, accessToken);
      setActionOutcomes((prev) => ({
        ...prev,
        [actionId]: res,
      }));
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Could not confirm this action.');
    } finally {
      setBusyActionId('');
    }
  };

  const handleCancelAction = async (actionId) => {
    if (!accessToken || busyActionId) return;
    setBusyActionId(actionId);
    setActionError('');
    try {
      const res = await apiClient.cancelBuddyAction(actionId, accessToken);
      setActionOutcomes((prev) => ({
        ...prev,
        [actionId]: {
          status: 'cancelled',
          message: res.message,
        },
      }));
    } catch (err) {
      if (err?.status === 401) {
        handleUnauthorized();
        return;
      }
      setActionError(err?.message || 'Could not cancel this action.');
    } finally {
      setBusyActionId('');
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!draft.trim()) return;
    sendMessage(draft);
  };

  const displayMessages = [welcomeMessage, ...messages];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Arena Buddy"
        subtitle={`AI venue companion for menus, quickest entrances, passes, shuttles, and visit plans at ${selectedVenue.name}.`}
      />

      <VenueSelector compact />

      {authStatus === 'loading' ? (
        <div className="rounded-xl border border-[#E3E6E1] bg-white p-6 text-sm text-[#46534D]">
          Checking your session...
        </div>
      ) : !isAuthenticated ? (
        <div className="rounded-xl border border-[#D8E2DC] bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <h2 className="font-display text-base font-bold text-[#142D25]">
                Sign in to chat with Arena Buddy
              </h2>
              <p className="text-sm text-[#46534D]">
                Sign in with your visitor account to ask about menus, check your digital passes and orders, and prepare verified food or shuttle bookings.
              </p>
            </div>
            <Link
              to="/login"
              className="inline-flex min-h-[44px] items-center justify-center rounded-lg bg-[#142D25] px-5 py-2.5 text-xs font-bold text-[#B9F34D]"
            >
              Sign in to continue
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Chat Thread */}
          <section
            aria-label="Arena Buddy conversation"
            className="flex min-h-[540px] flex-col rounded-xl border border-[#E3E6E1] bg-white lg:col-span-8"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E3E6E1] px-5 py-3.5">
              <div className="flex items-center gap-2.5">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
                  <Bot className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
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

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setRequireAccessible((v) => !v)}
                  aria-pressed={requireAccessible}
                  className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium cursor-pointer ${
                    requireAccessible
                      ? 'border-[#142D25] bg-[#142D25] text-[#B9F34D]'
                      : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#35433D]'
                  }`}
                >
                  <Accessibility className="h-3.5 w-3.5" aria-hidden="true" />
                  Accessible priority
                </button>
                <button
                  type="button"
                  onClick={handleNewConversation}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3 py-1.5 text-xs font-semibold text-[#18221D] hover:bg-[#F2F4F0] cursor-pointer"
                >
                  <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
                  New chat
                </button>
              </div>
            </div>

            <div className="max-h-[540px] flex-1 space-y-4 overflow-y-auto p-5">
              {displayMessages.map((msg) => {
                const isBuddy = msg.role === 'assistant';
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
                        <Bot className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                      ) : (
                        <User className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                      )}
                    </div>

                    <div className={`max-w-[86%] space-y-2.5 ${isBuddy ? '' : 'items-end'}`}>
                      <div
                        className={`rounded-xl px-4 py-3 ${
                          isBuddy
                            ? 'border border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D]'
                            : 'bg-[#142D25] text-white'
                        }`}
                      >
                        {isBuddy && msg.provider_mode === 'fallback' && msg.provider_notice ? (
                          <div
                            role="status"
                            className="mb-2 flex items-start gap-1.5 rounded-lg border border-[#E5C98B] bg-[#FDF9EC] px-2.5 py-1.5 text-[11px] font-medium text-[#5C4612]"
                          >
                            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            <span>{msg.provider_notice}</span>
                          </div>
                        ) : null}

                        <BuddyMarkdown text={msg.text} />

                        {isBuddy && Array.isArray(msg.tool_executions) && msg.tool_executions.length > 0 ? (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {msg.tool_executions.map((t, idx) => (
                              <span
                                key={`${t.tool_name}-${idx}`}
                                className="rounded-full border border-[#D8DED9] bg-white px-2 py-0.5 text-[10px] font-medium text-[#46534D]"
                              >
                                {t.label}
                              </span>
                            ))}
                          </div>
                        ) : null}

                        {msg.data_freshness ? (
                          <span
                            className={`mt-2 block text-[10px] ${
                              isBuddy ? 'text-[#526059]' : 'text-[#C6D5CE]'
                            }`}
                          >
                            {msg.data_freshness}
                          </span>
                        ) : null}
                      </div>

                      {isBuddy && Array.isArray(msg.cards) && msg.cards.length > 0 ? (
                        <div className="space-y-2">
                          {msg.cards.map((card, cIdx) => (
                            <BuddyRecommendationCard
                              key={`${msg.id}-card-${card.card_type}-${cIdx}`}
                              card={card}
                            />
                          ))}
                        </div>
                      ) : null}

                      {isBuddy && msg.pending_action ? (
                        <BuddyPendingActionCard
                          action={msg.pending_action}
                          outcome={actionOutcomes[msg.pending_action.action_id]}
                          busyActionId={busyActionId}
                          onConfirm={handleConfirmAction}
                          onCancel={handleCancelAction}
                        />
                      ) : null}
                    </div>
                  </div>
                );
              })}

              {isSending ? (
                <div role="status" aria-live="polite" className="flex items-start gap-3">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
                    <Bot className="h-4 w-4 animate-pulse" strokeWidth={1.75} aria-hidden="true" />
                  </div>
                  <div className="rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] px-4 py-3 text-xs font-medium text-[#46534D]">
                    {progressText || 'Checking live venue details...'}
                  </div>
                </div>
              ) : null}

              <div ref={messagesEndRef} />
            </div>

            {errorMessage || actionError ? (
              <div
                role="alert"
                className="mx-4 mb-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E6C7C2] bg-[#FDF3F0] px-3.5 py-2.5 text-xs text-[#7A2A18]"
              >
                <span>{errorMessage || actionError}</span>
                {lastFailedPrompt ? (
                  <button
                    type="button"
                    onClick={() => sendMessage(lastFailedPrompt)}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded border border-[#D8A59D] bg-white px-2.5 py-1 text-xs font-semibold text-[#7A2A18] cursor-pointer"
                  >
                    <RotateCcw className="h-3 w-3" aria-hidden="true" />
                    Retry
                  </button>
                ) : null}
              </div>
            ) : null}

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
                  disabled={isSending}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder={`Ask about ${selectedVenue.name} menus, queues, shuttles, or orders...`}
                  className="min-h-[44px] flex-1 rounded-lg border border-[#D8DED9] bg-white px-3.5 py-2 text-sm text-[#18221D] placeholder:text-[#5B6862] focus:border-[#142D25] focus:outline-none disabled:opacity-60"
                />
                <button
                  type="submit"
                  disabled={!draft.trim() || isSending}
                  className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold ${
                    !draft.trim() || isSending
                      ? 'border border-[#D8DED9] bg-[#F2F4F0] text-[#5B6862] cursor-not-allowed'
                      : 'bg-[#142D25] text-white hover:bg-[#1C3D32] cursor-pointer'
                  }`}
                >
                  <Send className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                  Send
                </button>
              </div>
            </form>
          </section>

          {/* Suggestions + Conversation History */}
          <aside className="space-y-4 lg:col-span-4">
            <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                <h2 className="font-display text-sm font-bold text-[#18221D]">
                  Try Asking
                </h2>
              </div>
              <p className="mt-1 text-xs text-[#526059]">
                Tap any suggestion to ask Arena Buddy using live {selectedVenue.name} data.
              </p>
              <div className="mt-3 space-y-2">
                {suggestedFollowups.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={isSending}
                    onClick={() => sendMessage(prompt)}
                    className="min-h-[44px] w-full rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3.5 py-2.5 text-left text-xs font-medium text-[#18221D] transition-colors hover:border-[#142D25] hover:bg-[#F2F4F0] disabled:opacity-50 cursor-pointer"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-[#E3E6E1] bg-white p-5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
                  <h2 className="font-display text-sm font-bold text-[#18221D]">
                    Recent Chats
                  </h2>
                </div>
                {loadingHistory ? (
                  <span className="text-[11px] text-[#526059]">Loading...</span>
                ) : null}
              </div>

              {conversations.length === 0 ? (
                <p className="mt-2 text-xs text-[#526059]">
                  Your saved {selectedVenue.name} conversations will appear here.
                </p>
              ) : (
                <div className="mt-3 space-y-2">
                  {conversations.map((conv) => {
                    const isSelected = conv.conversation_id === activeConversationId;
                    return (
                      <div
                        key={conv.conversation_id}
                        className={`flex items-center gap-1.5 rounded-lg border p-2 text-xs ${
                          isSelected
                            ? 'border-[#142D25] bg-[#F1FCE0]'
                            : 'border-[#E3E6E1] bg-[#FAFAF7]'
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => handleSelectConversation(conv.conversation_id)}
                          className="min-h-[38px] flex-1 truncate text-left font-medium text-[#18221D] cursor-pointer"
                        >
                          <div className="truncate font-semibold">{conv.title}</div>
                          <div className="truncate text-[11px] text-[#526059]">
                            {conv.message_count} messages
                          </div>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteConversation(conv.conversation_id)}
                          aria-label={`Delete conversation ${conv.title}`}
                          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-[#526059] hover:bg-white hover:text-[#7A2A18] cursor-pointer"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="flex items-start gap-2.5 rounded-xl border border-[#E3E6E1] bg-white p-4 text-xs text-[#526059]">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#142D25]" strokeWidth={1.75} aria-hidden="true" />
              <p>
                Arena Buddy prepares food orders and shuttle bookings with live prices and availability, then asks for your explicit confirmation before submitting.
              </p>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
