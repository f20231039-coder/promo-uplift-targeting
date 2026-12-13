"use client";

import { useState, type FormEvent } from "react";
import type { AgentAnswer, Cell } from "./types";

const EXAMPLES = [
  "Which age band had the highest lift?",
  "How many test-split customers fall in each quadrant?",
  "What is the recommended targeting share for each SMS cost level?",
  "What is the Qini AUC of every model on the test split?",
];

function formatCell(value: Cell): string {
  if (value === null) return "—";
  if (typeof value === "number") {
    return Number.isInteger(value) ? value.toLocaleString("en-US") : value.toLocaleString("en-US", { maximumFractionDigits: 4 });
  }
  return String(value);
}

export default function AskPage() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AgentAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(q: string) {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setQuestion(trimmed);
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(typeof data.detail === "string" ? data.detail : "Something went wrong. Try again.");
      } else {
        setResult(data as AgentAnswer);
      }
    } catch {
      setError("Network error. Is the web server still running?");
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void submit(question);
  }

  return (
    <main className="mx-auto w-full max-w-4xl px-5 py-10">
      <header className="mb-8">
        <p className="text-sm font-medium uppercase tracking-wide text-teal-700">Who Needs the Nudge?</p>
        <h1 className="mt-1 text-3xl font-semibold text-stone-900">Ask the campaign data</h1>
        <p className="mt-2 max-w-2xl text-stone-600">
          Ask a question in plain English about the 2019 X5 SMS experiment, the uplift models or the targeting
          policy. The agent writes read-only SQL, checks it against safety rules, runs it and explains the result.
        </p>
      </header>

      <form onSubmit={onSubmit} className="flex flex-col gap-3 sm:flex-row">
        <label htmlFor="question" className="sr-only">Your question</label>
        <input
          id="question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={1000}
          placeholder="e.g. Which age band had the highest lift?"
          className="flex-1 rounded-lg border border-stone-300 bg-white px-4 py-3 text-stone-900 shadow-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="rounded-lg bg-teal-700 px-6 py-3 font-medium text-white shadow-sm transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:bg-stone-300"
        >
          {loading ? "Thinking…" : "Ask"}
        </button>
      </form>

      <div className="mt-3 flex flex-wrap gap-2" aria-label="Example questions">
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            type="button"
            onClick={() => void submit(ex)}
            disabled={loading}
            className="rounded-full border border-stone-300 bg-white px-3 py-1 text-sm text-stone-700 hover:border-teal-600 hover:text-teal-800 disabled:opacity-50"
          >
            {ex}
          </button>
        ))}
      </div>

      <section aria-live="polite" className="mt-8 space-y-5">
        {loading && <p className="text-stone-500">Writing and checking the SQL…</p>}

        {error && (
          <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-red-800">
            {error}
          </div>
        )}

        {result && (
          <>
            {(result.blocked || result.refused) && (
              <div
                role="status"
                data-testid="banner"
                className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-amber-900"
              >
                <span className="font-semibold">{result.blocked ? "Blocked by a safety rule" : "Out of scope"}</span>
                {result.reason && <span className="ml-2 font-mono text-sm">({result.reason})</span>}
              </div>
            )}

            <div className="rounded-lg border border-stone-200 bg-white px-5 py-4 shadow-sm">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-stone-500">Answer</h2>
              <p className="mt-2 whitespace-pre-line text-lg text-stone-900" data-testid="answer">{result.answer}</p>
            </div>

            {result.sql && (
              <div>
                <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-stone-500">SQL</h2>
                <pre
                  data-testid="sql"
                  className="overflow-x-auto rounded-lg bg-stone-900 px-4 py-3 font-mono text-sm leading-relaxed text-stone-100"
                >
                  <code>{result.sql}</code>
                </pre>
              </div>
            )}

            {result.columns.length > 0 && (
              <div>
                <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-stone-500">
                  Result <span className="font-normal normal-case">({result.rows.length} row{result.rows.length === 1 ? "" : "s"})</span>
                </h2>
                <div className="max-h-96 overflow-auto rounded-lg border border-stone-200 bg-white shadow-sm">
                  <table className="w-full text-left text-sm" data-testid="result-table">
                    <thead className="sticky top-0 bg-stone-100 text-stone-700">
                      <tr>
                        {result.columns.map((c) => (
                          <th key={c} scope="col" className="px-3 py-2 font-medium">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {result.rows.map((row, i) => (
                        <tr key={i} className="border-t border-stone-100">
                          {row.map((cell, j) => (
                            <td key={j} className={`px-3 py-2 ${typeof cell === "number" ? "text-right tabular-nums" : ""}`}>
                              {formatCell(cell)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <p className="text-xs text-stone-500" data-testid="meta">
              Model {result.model} · {result.retries} {result.retries === 1 ? "retry" : "retries"} ·{" "}
              {(result.latency_ms / 1000).toFixed(1)} s
            </p>
          </>
        )}
      </section>

      <footer className="mt-12 border-t border-stone-200 pt-4 text-xs text-stone-500">
        Read-only access to campaign marts and analysis tables. Individual customer IDs are never shown. Money is
        roubles (original, 2019); SMS costs and margins are assumptions.
      </footer>
    </main>
  );
}
