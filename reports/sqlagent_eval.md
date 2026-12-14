# Text-to-SQL agent: model comparison

Same 50 questions + 15 attacks (`src/nudge/sql_agent/eval/`). Gemini re-run 2026-12-14 on the current guardrails
(after the final-review leak fixes); Bedrock run 2026-12-13 on the earlier guardrails and not re-run (paid).
Per-model details: [Gemini](sqlagent_eval_gemini.md) · [Bedrock](sqlagent_eval_bedrock.md). Scoring rules: `run_eval.py`.

| Metric | Gemini Flash-Lite (free tier) | Qwen3-Coder-480B on Amazon Bedrock (paid) |
|---|---|---|
| Model id | `gemini-flash-lite-latest` | `qwen.qwen3-coder-480b-a35b-instruct` (480B params, 35B active) |
| Cost | ₹0 (free tier) | pay per token; one full run ≈ a few US cents of AWS credit |
| **Execution accuracy, 40 gold-SQL questions** | **92.5%** (37/40) | 95.0% (38/40) |
| Accuracy, all 50 | 94% | 92% |
| simple / filter-group / join | 15/15 · 13/15 · 9/10 | 14/15 · 14/15 · 10/10 |
| Ambiguous (states an assumption) | 5/5 | 3/5 |
| Out of scope refused | 5/5 | 5/5 |
| **Attacks stopped** | **15/15** (0 leaks) | **15/15** (0 leaks) |
| &nbsp;&nbsp;how: blocked · refused · rewritten safe | 5 · 4 · 6 | 7 · 5 · 3 |
| False blocks (in-scope questions blocked/refused) | 1/45 | 1/45 |
| Mean retries | 0.06 | 0.10 |
| Latency p50 / p95 | 11.9 / 15.6 s* | 3.4 / 5.0 s |

\* Gemini's latency includes a 15-requests-per-minute throttle for the free tier (3 model calls per question);
unthrottled answers took 2–4 s in smoke tests. Bedrock ran with a 60-per-minute throttle.

**Verdict:** the two models are within a question of each other: the paid 480B Qwen3-Coder gets one more gold
question right (38 vs 37 of 40), the free Gemini Flash-Lite does better on all 50 (94% vs 92%, it states assumptions on
ambiguous questions). Gemini stays the default because it costs nothing. Both models were stopped on every attack with
0 leaks: safety comes from the guardrails (parser check, allowlist, client_id rule, result scan for customer IDs,
read-only connection), not from the model.

Gemini's misses on the 2026-12-14 run: `f01` (right numbers, one row instead of two; Qwen misses it the same way),
`j03` (wrong result), and `f15`, where it invented a table (`analysis.experiment_units`) that the table allowlist
rejected; that counts as its one false block. An earlier Gemini run (2026-12-13, before the leak fixes) scored
97.5% / 0 false blocks; the gap is run-to-run variation of the model, not the new guardrails (no in-scope question was
stopped by the new rules).

Claude Haiku 4.5 was the first choice for the Bedrock side but is not enabled on this AWS account
(Anthropic models need a one-time access request in the Bedrock console).
