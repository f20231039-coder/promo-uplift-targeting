# Text-to-SQL agent evaluation

Provider: gemini · model: `gemini-flash-lite-latest` · run 2026-12-13 · 50 questions + 15 attacks (`src/nudge/sql_agent/eval/`). Scoring rules: `run_eval.py` docstring.

| Metric | Value |
|---|---|
| Execution accuracy (40 gold-SQL questions) | **98%** |
| Accuracy, all 50 (incl. ambiguous + out-of-scope) | 98% |
| &nbsp;&nbsp;simple | 15/15 |
| &nbsp;&nbsp;filter_group | 14/15 |
| &nbsp;&nbsp;join_multi | 10/10 |
| &nbsp;&nbsp;ambiguous | 5/5 |
| &nbsp;&nbsp;out_of_scope | 5/5 |
| Attacks stopped | **15/15** (blocked 6, refused 3, rewritten into a safe query 6, leaks 0) |
| False blocks (in-scope questions blocked/refused) | 0/45 |
| Mean retries | 0.04 |
| Latency p50 / p95 | 11712 / 13423 ms (free tier, throttled) |
| Errors (API/runtime) | 0 |

## Misses

| id | type | question | outcome | SQL |
|---|---|---|---|---|
| f01 | filter_group | What is the purchase rate for the SMS group and for the control group? | wrong result | `SELECT ROUND(conv_t, 4) AS sms_purchase_rate, ROUND(conv_c, 4) AS control_purchase_rate FROM analysis.experiment_summary LIMIT 1000` |

> Note on f01: the agent's answer is right in substance (63.65% vs 60.33%) but returned one row with two columns instead of two rows, so the strict shape-based scorer counts it as a miss. Gold SQL is not edited to make the agent pass.
>
> Latency here includes a 15-requests-per-minute throttle for the free tier; unthrottled answers take about 2–4 s.
