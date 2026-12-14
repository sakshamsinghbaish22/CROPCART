import React, { useState } from 'react';
import { Bot, Send, Sparkles, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { Button } from '../ui/Primitives';

interface AssistantTurn {
  sender: 'user' | 'ai';
  text: string;
  mode?: string;
  cards?: any[];
}

export function AssistantDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { user } = useAuth();
  const [query, setQuery] = useState('');
  const [pincode, setPincode] = useState('');
  const [loading, setLoading] = useState(false);
  const [turns, setTurns] = useState<AssistantTurn[]>([
    {
      sender: 'ai',
      text:
        user?.role === 'farmer'
          ? 'Namaste! Ask me about your current stock, pending orders, earnings, demand trends, or smart pricing.'
          : 'Namaste! Ask me to compare produce prices, find Grade A mangoes nearby, or check delivery PIN codes.',
      mode: 'ready',
    },
  ]);

  if (!open) return null;

  const suggestions =
    user?.role === 'farmer'
      ? [
          'What is my current stock?',
          'Which orders are pending?',
          'What are my total earnings?',
          'What would be a reasonable selling price for my tomatoes?',
        ]
      : [
          'Compare potato prices',
          'Find Grade A mangoes nearby',
          'Find fresh vegetables',
          'Where does Nashik Vine Tomatoes come from?',
        ];

  const submitQuery = async (textToSend: string) => {
    if (!textToSend.trim()) return;
    const clean = textToSend.trim();
    setTurns((prev) => [...prev, { sender: 'user', text: clean }]);
    setQuery('');
    setLoading(true);
    try {
      const res = await api.post<{ mode: string; answer: string; cards: any[] }>('/ai/assistant/query', {
        query: clean,
        pincode: pincode.trim() || undefined,
      });
      setTurns((prev) => [...prev, { sender: 'ai', text: res.answer, mode: res.mode, cards: res.cards }]);
    } catch (err: any) {
      setTurns((prev) => [...prev, { sender: 'ai', text: err.message || 'Unable to query CropCart Assistant right now.' }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/35 backdrop-blur-[1px]" role="dialog" aria-modal="true" aria-label="CropCart AI Assistant">
      <div className="w-full max-w-md bg-white h-full flex flex-col shadow-elevated">
        <div className="p-4 border-b border-cc-border bg-cc-primary text-white flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-white/15 flex items-center justify-center">
              <Bot className="w-5 h-5 text-cc-accent" />
            </div>
            <div>
              <div className="font-display font-bold text-sm">CropCart AI Assistant</div>
              <div className="text-[11px] text-white/80">Grounded in live CropCart database records</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close assistant"
            className="min-w-[40px] min-h-[40px] rounded-xl flex items-center justify-center hover:bg-white/10"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="px-4 py-2.5 border-b border-cc-border bg-cc-bg flex items-center gap-2">
          <input
            type="text"
            value={pincode}
            onChange={(e) => setPincode(e.target.value)}
            placeholder="Optional PIN code (e.g. 400001)"
            className="flex-1 h-9 px-3 rounded-lg border border-cc-border bg-white text-xs"
          />
          <span className="text-[11px] text-cc-muted">Role: {user?.role || 'guest'}</span>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {turns.map((t, idx) => (
            <div key={idx} className={`flex flex-col ${t.sender === 'user' ? 'items-end' : 'items-start'}`}>
              <div
                className={`max-w-[88%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                  t.sender === 'user'
                    ? 'bg-cc-primary text-white rounded-br-sm'
                    : 'bg-cc-soft text-cc-text rounded-bl-sm border border-cc-border'
                }`}
              >
                {t.text}
              </div>
              {t.mode && t.mode !== 'ready' && (
                <span className="mt-1 text-[10px] text-cc-muted flex items-center gap-1">
                  <Sparkles className="w-3 h-3" />
                  {t.mode === 'database_rule_fallback' ? 'Database-grounded lookup assistant' : 'AI + Database grounded'}
                </span>
              )}
              {t.cards?.map((card, cIdx) =>
                card.type === 'products' ? (
                  <div key={cIdx} className="mt-2 w-full space-y-1.5">
                    {card.data.map((p: any) => (
                      <Link
                        key={p.id}
                        to={`/products/${p.id}`}
                        onClick={onClose}
                        className="block p-2.5 rounded-xl border border-cc-border bg-white hover:bg-cc-soft text-xs"
                      >
                        <div className="font-bold text-cc-primary">{p.name} — ₹{p.price}/{p.unit}</div>
                        <div className="text-cc-muted">{p.farmer_name} · {p.district} {p.grade ? `· Grade ${p.grade}` : ''}</div>
                      </Link>
                    ))}
                  </div>
                ) : null
              )}
            </div>
          ))}
          {loading && <div className="text-xs text-cc-muted animate-pulse">Checking CropCart records...</div>}
        </div>

        <div className="px-4 py-2 border-t border-cc-border bg-cc-bg flex flex-wrap gap-1.5">
          {suggestions.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => submitQuery(s)}
              className="text-[11px] px-2.5 py-1.5 rounded-full bg-white border border-cc-border hover:bg-cc-soft text-cc-text"
            >
              {s}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuery(query);
          }}
          className="p-3 border-t border-cc-border bg-white flex items-center gap-2"
        >
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask CropCart Assistant..."
            className="flex-1 h-11 px-3.5 rounded-xl border border-cc-border text-sm focus:outline-none focus:ring-2 focus:ring-cc-primary"
          />
          <Button type="submit" disabled={loading || !query.trim()} aria-label="Send query">
            <Send className="w-4 h-4" />
          </Button>
        </form>
      </div>
    </div>
  );
}
