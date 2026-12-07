import { useEffect, useRef, useState } from "react";
import { api } from "../api/client.js";
import { Button, Card, Message, inputClass } from "../components/ui.jsx";

const EXAMPLES = [
  "Which products need attention this week?",
  "Why is the laptop marked high risk?",
  "Summarise next month's expected demand.",
  "Show recent customer orders and payment status.",
  "What purchase orders are placed with big companies?",
  "How much sales revenue and GST have we collected?",
  "Give me a stock overview.",
];

export default function Assistant() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function ask(text) {
    const q = text.trim();
    if (q.length < 2 || busy) return;
    setError("");
    setBusy(true);
    setQuestion("");
    setMessages((m) => [...m, { role: "user", text: q }]);
    try {
      const res = await api("/ai/ask", { method: "POST", body: { question: q } });
      setMessages((m) => [...m, { role: "assistant", text: res.answer, sources: res.sources, disclaimer: res.disclaimer }]);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold">Inventory assistant</h1>
      <p className="text-sm text-slate-600">
        Ask about stock levels, risk, demand forecasts and reorder suggestions. Answers come from SmartERP&apos;s own calculations. The
        assistant cannot create orders or change data.
      </p>
      <Message error={error} />

      <Card>
        <div className="mb-4 flex flex-wrap gap-2">
          {EXAMPLES.map((e) => (
            <button
              key={e}
              onClick={() => ask(e)}
              disabled={busy}
              className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              {e}
            </button>
          ))}
        </div>

        <div className="mb-4 max-h-[28rem] min-h-[10rem] space-y-3 overflow-y-auto rounded-md bg-slate-50 p-3">
          {!messages.length && <p className="text-sm text-slate-500">Pick an example above or type your own question.</p>}
          {messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
              <div
                className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                  m.role === "user" ? "bg-indigo-600 text-white" : "border border-slate-200 bg-white text-slate-800"
                }`}
              >
                <p className="whitespace-pre-wrap">{m.text}</p>
                {m.role === "assistant" && (
                  <p className="mt-2 border-t border-slate-100 pt-1 text-xs text-slate-400">
                    Source: {m.sources?.join(", ") || "none"}. {m.disclaimer}
                  </p>
                )}
              </div>
            </div>
          ))}
          {busy && <p className="text-sm text-slate-500">Working…</p>}
          <div ref={endRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(question);
          }}
          className="flex gap-2"
        >
          <input
            className={inputClass}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. Why is the laptop marked high risk?"
            maxLength={500}
          />
          <Button type="submit" disabled={busy || question.trim().length < 2}>
            Ask
          </Button>
        </form>
      </Card>
    </>
  );
}
