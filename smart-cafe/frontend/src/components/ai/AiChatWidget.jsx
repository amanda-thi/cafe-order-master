import { MessageCircle, Send, Sparkles, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useCustomer } from '../../hooks/useCustomer.jsx';
import { apiRequest } from '../../services/apiClient.js';
import { cn } from '../../utils/cn.js';

const MAX_INPUT = 500;

const INITIAL_SUGGESTIONS = [
  'Menu apa yang direkomendasikan?',
  'Apakah ada promo?',
  'Jam berapa cafe buka?',
  'Apakah ada Wi-Fi?',
];

const ERROR_COPY = {
  AI_NOT_CONFIGURED: 'Asisten AI belum dikonfigurasi untuk cafe ini. Silakan tanya staf cafe kami.',
  AI_UNAVAILABLE: 'Asisten AI sedang tidak tersedia. Silakan coba lagi atau tanya staf cafe kami.',
  AI_RATE_LIMITED: 'Pertanyaan terlalu cepat. Tunggu sebentar lalu coba lagi, ya.',
  SESSION_EXPIRED: 'Sesi Anda sudah berakhir. Pindai ulang kode QR di meja untuk melanjutkan.',
};

function greeting(cafeName) {
  return `Halo! Saya asisten AI ${cafeName ? `di ${cafeName}` : 'cafe ini'}. Tanyakan menu, promo, fasilitas, atau info cafe lainnya.`;
}

/** Floating customer AI assistant. Uses only the backend's cafe-scoped retrieval. */
export default function AiChatWidget() {
  const { session, menu, isDemo } = useCustomer();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [suggestions, setSuggestions] = useState(INITIAL_SUGGESTIONS);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const endRef = useRef(null);
  const inputRef = useRef(null);

  const cafeName = menu?.cafe?.name || session?.cafe?.name || '';
  const token = session?.session_token;
  const demoMode = isDemo || !token || token === 'demo-session';

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end' });
  }, [messages, sending, open]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  const send = async (rawText) => {
    const text = (rawText ?? input).trim();
    if (!text || sending) return;
    if (text.length > MAX_INPUT) return;
    if (demoMode) return;
    setInput('');
    setSuggestions([]);
    setMessages((prev) => [...prev, { role: 'user', text }]);
    setSending(true);
    try {
      const data = await apiRequest('/public/ai/chat', {
        method: 'POST',
        auth: false,
        body: JSON.stringify({ session_token: token, message: text }),
      });
      setMessages((prev) => [...prev, { role: 'assistant', text: data.answer, sources: data.sources || [] }]);
      if (data.suggested_questions?.length) setSuggestions(data.suggested_questions);
    } catch (err) {
      const copy = ERROR_COPY[err?.code] || 'Maaf, asisten AI gagal menjawab. Silakan coba lagi atau tanya staf cafe.';
      setMessages((prev) => [...prev, { role: 'assistant', text: copy, error: true }]);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    send();
  };

  return (
    <>
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Buka asisten AI"
          className="fixed right-4 bottom-20 z-40 flex min-h-12 items-center gap-2 rounded-full bg-primary px-4 text-sm font-bold text-white shadow-lg shadow-primary/30 hover:bg-primary-strong"
        >
          <MessageCircle className="size-5" aria-hidden="true" />
          Tanya AI
        </button>
      )}

      {open && (
        <section
          aria-label="Asisten AI cafe"
          className="fixed inset-x-3 bottom-20 z-50 flex max-h-[min(70dvh,34rem)] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl sm:inset-x-auto sm:right-4 sm:w-[24rem]"
        >
          <header className="flex items-center gap-2 border-b border-line bg-roast px-4 py-3 text-white">
            <span className="grid size-8 shrink-0 place-items-center rounded-full bg-white/15">
              <Sparkles className="size-4" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-extrabold">Asisten AI</p>
              <p className="truncate text-xs text-white/75">Menjawab dari info resmi cafe ini</p>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Tutup asisten AI"
              className="grid size-10 shrink-0 place-items-center rounded-full hover:bg-white/15"
            >
              <X className="size-5" aria-hidden="true" />
            </button>
          </header>

          <div className="flex-1 space-y-3 overflow-y-auto p-3" aria-live="polite">
            <div className="max-w-[90%] rounded-2xl rounded-tl-sm bg-canvas px-3 py-2 text-sm">
              {greeting(cafeName)}
            </div>

            {messages.map((message, index) => (
              <div
                key={index}
                className={cn(
                  'max-w-[90%] rounded-2xl px-3 py-2 text-sm whitespace-pre-line',
                  message.role === 'user'
                    ? 'ml-auto rounded-tr-sm bg-primary text-white'
                    : message.error
                      ? 'rounded-tl-sm border border-amber-200 bg-amber-50 text-amber-900'
                      : 'rounded-tl-sm bg-canvas',
                )}
              >
                {message.text}
                {message.role === 'assistant' && message.sources?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {message.sources.map((source, sourceIndex) => (
                      <span
                        key={`${source.type}-${sourceIndex}`}
                        className="rounded-full border border-line bg-surface px-2 py-0.5 text-[11px] font-semibold text-muted"
                      >
                        {source.title}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {sending && (
              <div className="max-w-[90%] rounded-2xl rounded-tl-sm bg-canvas px-3 py-2 text-sm text-muted">
                Sedang menyiapkan jawaban…
              </div>
            )}
            <div ref={endRef} />
          </div>

          {demoMode ? (
            <p className="border-t border-line bg-canvas p-3 text-xs text-muted">
              Asisten AI memerlukan koneksi ke server. Mode data contoh aktif, jadi chat dinonaktifkan.
            </p>
          ) : (
            <>
              {suggestions.length > 0 && !sending && (
                <div className="flex flex-wrap gap-1.5 border-t border-line px-3 pt-3">
                  {suggestions.map((question) => (
                    <button
                      key={question}
                      type="button"
                      onClick={() => send(question)}
                      className="rounded-full border border-line bg-surface px-3 py-1.5 text-left text-xs font-semibold hover:bg-canvas"
                    >
                      {question}
                    </button>
                  ))}
                </div>
              )}
              <form onSubmit={handleSubmit} className="flex items-end gap-2 p-3">
                <div className="min-w-0 flex-1">
                  <label htmlFor="ai-chat-input" className="sr-only">
                    Pertanyaan untuk asisten AI
                  </label>
                  <input
                    id="ai-chat-input"
                    ref={inputRef}
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    maxLength={MAX_INPUT}
                    placeholder="Tulis pertanyaan…"
                    autoComplete="off"
                    disabled={sending}
                    className="h-11 w-full rounded-xl border border-line bg-surface px-3 text-base placeholder:text-muted disabled:bg-canvas sm:text-sm"
                  />
                  {input.length > MAX_INPUT - 80 && (
                    <p className="mt-1 text-right text-[11px] text-muted">
                      {input.length}/{MAX_INPUT}
                    </p>
                  )}
                </div>
                <button
                  type="submit"
                  disabled={sending || !input.trim()}
                  aria-label="Kirim pertanyaan"
                  className="grid size-11 shrink-0 place-items-center rounded-xl bg-primary text-white hover:bg-primary-strong disabled:opacity-50"
                >
                  <Send className="size-4" aria-hidden="true" />
                </button>
              </form>
            </>
          )}
        </section>
      )}
    </>
  );
}
