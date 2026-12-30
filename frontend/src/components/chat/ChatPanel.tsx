import { useState } from "react";
import { api } from "../../services/api";
import { useLabData } from "../../state/LabDataContext";
import type { ChatMessage } from "../../services/types";

const SUGGESTED_PROMPTS = [
  "What does this test measure?",
  "Why is this result marked high?",
  "How has this changed over time?",
];

export default function ChatPanel() {
  const { selectedTest } = useLabData();
  const [history, setHistory] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [usedLlmLast, setUsedLlmLast] = useState<boolean | null>(null);

  async function send(message: string) {
    if (!message.trim() || sending) return;
    const userMsg: ChatMessage = { role: "user", content: message };
    setHistory((h) => [...h, userMsg]);
    setInput("");
    setSending(true);
    try {
      const res = await api.chat(message, selectedTest, history);
      setHistory((h) => [...h, { role: "assistant", content: res.message }]);
      setUsedLlmLast(res.used_llm);
    } catch (e) {
      setHistory((h) => [
        ...h,
        {
          role: "assistant",
          content: "Something went wrong reaching the assistant. Is the backend running?",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="flex h-full flex-col rounded-lg border border-line bg-panel">
      <div className="border-b border-line px-4 py-3">
        <div className="text-sm font-medium text-ink">Ask LabInsight</div>
        <div className="text-xs text-muted">
          {selectedTest ? (
            <>Context: <span className="font-medium text-brand-600">{selectedTest}</span></>
          ) : (
            "No test selected — select one from Lab Results for focused answers"
          )}
        </div>
      </div>

      <div className="scrollbar-thin flex-1 space-y-3 overflow-y-auto px-4 py-4">
        {history.length === 0 && (
          <div className="space-y-2">
            <p className="text-sm text-muted">Try asking:</p>
            {SUGGESTED_PROMPTS.map((p) => (
              <button
                key={p}
                onClick={() => send(p)}
                className="block w-full rounded-md border border-line bg-paper px-3 py-2 text-left text-sm text-ink hover:border-brand-400"
              >
                {p}
              </button>
            ))}
          </div>
        )}

        {history.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[85%] rounded-lg px-3 py-2 text-sm leading-relaxed ${
                m.role === "user"
                  ? "bg-brand-500 text-white"
                  : "border border-line bg-paper text-ink"
              }`}
            >
              {m.content}
            </div>
          </div>
        ))}

        {sending && (
          <div className="flex justify-start">
            <div className="rounded-lg border border-line bg-paper px-3 py-2 text-sm text-muted">
              Thinking…
            </div>
          </div>
        )}
      </div>

      {usedLlmLast === false && (
        <div className="border-t border-line bg-status-unknown/5 px-4 py-1.5 text-[11px] text-muted">
          No LLM API key configured — using simplified rule-based responses.
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="flex gap-2 border-t border-line p-3"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about your results…"
          className="flex-1 rounded-md border border-line bg-paper px-3 py-2 text-sm outline-none focus:border-brand-400"
        />
        <button
          type="submit"
          disabled={sending}
          className="rounded-md bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600 disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </div>
  );
}
