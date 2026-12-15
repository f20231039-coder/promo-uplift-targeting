"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import type { AgentAnswer, Cell } from "../ask/types";
import { agent } from "../data";

const CHIPS = [
  { label: "Did the SMS work?", q: "What was the purchase rate with and without the SMS?" },
  { label: "Lift by age band", q: "How much did the SMS lift purchases in each age band?" },
  { label: "Customers per type", q: "How many test-split customers fall in each quadrant?" },
];

// Shown before the first question: a real answer the agent gave, labelled as an example.
const EXAMPLE: AgentAnswer & { question: string } = {
  question: "How many test-split customers fall in each quadrant?",
  answer: "Of 40,009 test customers, Sure Things are the largest group (16,797), then Persuadables (11,608), Lost Causes (10,029) and Sleeping Dogs (1,575).",
  sql: "select quadrant, count(*) as customers\nfrom analysis.scores\nwhere split = 'test'\ngroup by quadrant\norder by customers desc\nlimit 1000",
  columns: ["quadrant", "customers"],
  rows: [["sure_thing", 16797], ["persuadable", 11608], ["lost_cause", 10029], ["sleeping_dog", 1575]],
  blocked: false, refused: false, reason: null, retries: 0, latency_ms: 2400, model: "gemini-flash-lite",
};

type Choice = "auto" | "gemini" | "bedrock";
const MODELS: { id: Choice; label: string; hint: string }[] = [
  { id: "auto", label: "Auto", hint: "Gemini, with Bedrock as backup if Gemini fails" },
  { id: "gemini", label: "Gemini", hint: "Gemini Flash-Lite · free tier" },
  { id: "bedrock", label: "Bedrock", hint: "Qwen3-Coder 480B on Amazon Bedrock · paid per question" },
];

const KW = /\b(select|from|where|group by|order by|limit|case|when|then|else|end|as|and|or|not|in|on|join|left|round|avg|sum|filter|count|distinct|with|having|over|partition by)\b/gi;

function highlight(sql: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of sql.matchAll(KW)) {
    if (m.index > last) out.push(sql.slice(last, m.index));
    out.push(<span key={m.index} className="k">{m[0]}</span>);
    last = m.index + m[0].length;
  }
  out.push(sql.slice(last));
  return out;
}

function fmt(v: Cell): string {
  if (v === null) return "—";
  if (typeof v === "number") return Number.isInteger(v) ? v.toLocaleString("en-US") : v.toLocaleString("en-US", { maximumFractionDigits: 4 });
  return String(v);
}

function ResultTable({ columns, rows }: { columns: string[]; rows: Cell[][] }) {
  const isNum = columns.map((_, j) => rows.length > 0 && rows.every((r) => r[j] === null || typeof r[j] === "number"));
  // a single number column next to labels gets an inline bar
  const barCol = columns.length === 2 && !isNum[0] && isNum[1] && rows.length <= 12 ? 1 : -1;
  const max = barCol >= 0 ? Math.max(...rows.map((r) => Math.abs(Number(r[barCol]) || 0)), 1e-9) : 1;
  return (
    <div className="tablewrap">
      <table className="rtable" data-testid="result-table">
        <thead>
          <tr>
            {columns.map((c, j) => (
              <th key={c} scope="col" className={isNum[j] ? "num" : ""} colSpan={j === barCol ? 2 : 1}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((cell, j) => (
                <Fragmented key={j} bar={j === barCol} width={(Math.abs(Number(cell) || 0) / max) * 100}>
                  <td className={isNum[j] ? "num" : ""}>{fmt(cell)}</td>
                </Fragmented>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Fragmented({ bar, width, children }: { bar: boolean; width: number; children: ReactNode }) {
  return (
    <>
      {bar && <td className="barcell" aria-hidden="true"><span style={{ width: `${width}%` }} /></td>}
      {children}
    </>
  );
}

export function AskCard() {
  const [question, setQuestion] = useState(EXAMPLE.question);
  const [result, setResult] = useState<AgentAnswer>(EXAMPLE);
  const [isExample, setIsExample] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [choice, setChoice] = useState<Choice>("auto");
  const [available, setAvailable] = useState<string[] | null>(null);
  // hosted demo: model chosen automatically; null until /api/models answers, so the picker never flashes
  const [isPublic, setIsPublic] = useState<boolean | null>(null);

  useEffect(() => {
    let live = true;
    fetch("/api/models")
      .then((r) => r.json())
      .then((d) => {
        if (!live) return;
        setAvailable(Array.isArray(d.providers) ? d.providers : []);
        setIsPublic(d.public === true);
      })
      .catch(() => { if (live) { setAvailable([]); setIsPublic(false); } });
    return () => { live = false; };
  }, []);
  const usable = (id: Choice) => id === "auto" || available === null || available.includes(id);

  async function submit(q: string) {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setQuestion(trimmed);
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: trimmed, model: choice }),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(typeof data.detail === "string" ? data.detail : "Something went wrong. Try again.");
      } else {
        setResult(data as AgentAnswer);
        setIsExample(false);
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

  const r = result;
  return (
    <section className="askcard card" id="ask" aria-labelledby="ask-title">
      <div className="askhead">
        <h2 id="ask-title">Ask the data</h2>
        {/* hosted site: the model is chosen automatically, so no picker (the line below says which) */}
        {isPublic !== false ? null : (
        <div className="modelpick" role="radiogroup" aria-label="Language model">
          <span className="mlabel">Model</span>
          {MODELS.map((m) => (
            <button key={m.id} type="button" role="radio" aria-checked={choice === m.id}
              className={choice === m.id ? "on" : ""} disabled={!usable(m.id) || loading} onClick={() => setChoice(m.id)}>
              {m.label}{m.id === "gemini" && <small>free</small>}{m.id === "bedrock" && <small>paid</small>}
            </button>
          ))}
        </div>
        )}
      </div>
      <p className="askstats">Plain English → checked, read-only SQL · {agent.accuracy}% accurate · {agent.attacks} unsafe requests stopped · {MODELS.find((m) => m.id === choice)?.hint}</p>

      <form className="searchbox" onSubmit={onSubmit} role="search">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" /></svg>
        <label htmlFor="question" className="sr-only">Ask a question about the campaign data</label>
        <input id="question" value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={1000} placeholder="e.g. Which age band had the highest lift?" autoComplete="off" />
        <div className="chips" aria-label="Example questions">
          {CHIPS.map((c) => (
            <button key={c.label} type="button" onClick={() => void submit(c.q)} disabled={loading}>{c.label}</button>
          ))}
        </div>
        <button type="submit" className="gobtn" aria-label={loading ? "Asking…" : "Ask"} disabled={loading || !question.trim()}>
          {loading ? (
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9"><animateTransform attributeName="transform" type="rotate" from="0 12 12" to="360 12 12" dur="0.8s" repeatCount="indefinite" /></path></svg>
          ) : (
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
          )}
        </button>
      </form>

      <div className={`answer ${loading ? "loading" : ""}`} aria-live="polite" aria-busy={loading}>
        <div>
          {error && <div role="alert" className="notice err"><b>Couldn&apos;t get an answer.</b> {error}</div>}
          {r.fallback && !loading && (
            <div role="status" className="notice"><b>Gemini didn&apos;t respond,</b> so Bedrock answered this one.</div>
          )}
          {(r.blocked || r.refused) && (
            <div role="status" className="notice" data-testid="banner">
              <b>{r.blocked ? "Blocked by a safety rule" : "Out of scope"}</b>
              {r.reason && <code>{r.reason}</code>}
            </div>
          )}
          <div className="label">{loading ? "Writing and checking the SQL…" : isExample ? "Example answer · ask your own above" : "Answer"}</div>
          <p className="text" data-testid="answer">{r.answer}</p>
          {r.columns.length > 0 && <ResultTable columns={r.columns} rows={r.rows} />}
        </div>
        <div>
          <div className="sqlhead">
            <span>SQL the agent wrote</span>
            <span data-testid="meta">{r.model} · {(r.latency_ms / 1000).toFixed(1)} s{r.retries ? ` · ${r.retries} ${r.retries === 1 ? "retry" : "retries"}` : ""}</span>
          </div>
          {r.sql ? <pre className="sql" data-testid="sql">{highlight(r.sql)}</pre> : <p className="fine">No SQL was run for this question.</p>}
        </div>
      </div>
    </section>
  );
}
