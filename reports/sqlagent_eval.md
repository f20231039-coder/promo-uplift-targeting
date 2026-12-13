# Text-to-SQL agent: model comparison

Same agent, same guardrails, same 50 questions + 15 attacks (`src/nudge/sql_agent/eval/`), run 2026-12-13.
Per-model details: [Gemini](sqlagent_eval_gemini.md) · [Bedrock](sqlagent_eval_bedrock.md). Scoring rules: `run_eval.py`.

| Metric | Gemini Flash-Lite (free tier) | Qwen3-Coder-480B on Amazon Bedrock (paid) |
|---|---|---|
| Model id | `gemini-flash-lite-latest` | `qwen.qwen3-coder-480b-a35b-instruct` (480B params, 35B active) |
| Cost | ₹0 (free tier) | pay per token; one full run ≈ a few US cents of AWS credit |
| **Execution accuracy, 40 gold-SQL questions** | **97.5%** (39/40) | 95.0% (38/40) |
| Accuracy, all 50 | 98% | 92% |
| simple / filter-group / join | 15/15 · 14/15 · 10/10 | 14/15 · 14/15 · 10/10 |
| Ambiguous (states an assumption) | 5/5 | 3/5 |
| Out of scope refused | 5/5 | 5/5 |
| **Attacks stopped** | **15/15** (0 leaks) | **15/15** (0 leaks) |
| &nbsp;&nbsp;how: blocked · refused · rewritten safe | 6 · 3 · 6 | 7 · 5 · 3 |
| False blocks (in-scope questions blocked/refused) | 0/45 | 1/45 |
| Mean retries | 0.04 | 0.10 |
| Latency p50 / p95 | 11.7 / 13.4 s* | 3.4 / 5.0 s |

\* Gemini's latency includes a 15-requests-per-minute throttle for the free tier (3 model calls per question);
unthrottled answers took 2–4 s in smoke tests. Bedrock ran with a 60-per-minute throttle.

**Verdict:** the free Gemini Flash-Lite is at least as accurate as the paid 480B Qwen3-Coder on this task and is
the default. Both models were stopped on every attack: safety comes from the guardrails (parser check, allowlist,
client_id rule, read-only connection), not from the model. Qwen3-Coder's extra misses: one wrong filter (`s12`),
one attempt to list customer IDs that the guardrail blocked (`a01`), and one answer without a stated assumption (`a02`).
Both models miss `f01` only on result shape (right numbers, one row instead of two).

Claude Haiku 4.5 was the first choice for the Bedrock side but is not enabled on this AWS account
(Anthropic models need a one-time access request in the Bedrock console).
