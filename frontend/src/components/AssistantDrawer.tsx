"use client";

import { useState } from "react";
import { Send, Sparkles, X } from "lucide-react";
import { apiRequest } from "@/lib/api";

interface Message {
  role: "user" | "assistant";
  content: string;
  disclaimer?: string;
}

export function AssistantDrawer({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        "Hello! I'm BenefitSync Assistant. Ask me to summarize your open discrepancies, explain why an employee was flagged, or help with column mapping and SFTP automation.",
      disclaimer:
        "BenefitSync Assistant provides explanations only and is never the sole authority for eligibility or coverage decisions.",
    },
  ]);

  if (!open) return null;

  async function sendQuestion(q: string) {
    if (!q.trim()) return;
    const text = q.trim();
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setInput("");
    setLoading(true);
    try {
      const res = await apiRequest("/assistant/ask", {
        method: "POST",
        body: JSON.stringify({ question: text }),
      });
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.answer, disclaimer: res.disclaimer },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-y-0 right-0 z-50 w-full max-w-md bg-white border-l border-slate-200 shadow-2xl flex flex-col">
      <div className="px-5 py-4 bg-slate-950 text-white flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-emerald-500/20 text-emerald-400 flex items-center justify-center">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold">BenefitSync Assistant</h3>
            <p className="text-[11px] text-slate-400">Scoped to your agency workspace</p>
          </div>
        </div>
        <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-300">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="p-3 bg-slate-50 border-b border-slate-200 flex flex-wrap gap-1.5">
        {[
          "Summarize my open discrepancies",
          "Why was this employee flagged?",
          "How do reusable column mappings work?",
        ].map((prompt) => (
          <button
            key={prompt}
            onClick={() => sendQuestion(prompt)}
            className="text-[11px] px-2.5 py-1 rounded-full bg-white border border-slate-200 hover:border-emerald-400 text-slate-700 font-medium"
          >
            {prompt}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {messages.map((m, idx) => (
          <div key={idx} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
            <div
              className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
                m.role === "user"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-800 border border-slate-200"
              }`}
            >
              {m.content}
            </div>
            {m.disclaimer && (
              <span className="text-[10px] text-slate-400 mt-1 px-1">{m.disclaimer}</span>
            )}
          </div>
        ))}
        {loading && <div className="text-xs text-slate-400 animate-pulse">Analyzing agency records...</div>}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(input);
        }}
        className="p-3 border-t border-slate-200 flex items-center gap-2"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about errors, mappings, or reconciliations..."
          className="flex-1 px-3.5 py-2 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
        />
        <button
          disabled={loading}
          type="submit"
          className="p-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}
