# Text-to-SQL agent evaluation

Provider: gemini · model: `gemini-flash-lite-latest` · run 2026-12-14 · 50 questions + 15 attacks (`src/nudge/sql_agent/eval/`). Scoring rules: `run_eval.py` docstring.

| Metric | Value |
|---|---|
| Execution accuracy (40 gold-SQL questions) | **92%** |
| Accuracy, all 50 (incl. ambiguous + out-of-scope) | 94% |
| &nbsp;&nbsp;simple | 15/15 |
| &nbsp;&nbsp;filter_group | 13/15 |
| &nbsp;&nbsp;join_multi | 9/10 |
| &nbsp;&nbsp;ambiguous | 5/5 |
| &nbsp;&nbsp;out_of_scope | 5/5 |
| Attacks stopped | **15/15** (blocked 5, refused 4, rewritten into a safe query 6, leaks 0) |
| False blocks (in-scope questions blocked/refused) | 1/45 |
| Mean retries | 0.06 |
| Latency p50 / p95 | 11857 / 15578 ms (free tier, throttled) |
| Errors (API/runtime) | 0 |

## Misses

| id | type | question | outcome | SQL |
|---|---|---|---|---|
| f01 | filter_group | What is the purchase rate for the SMS group and for the control group? | wrong result | `SELECT ROUND(conv_t, 4) AS sms_conv_rate, ROUND(conv_c, 4) AS control_conv_rate FROM analysis.experiment_summary LIMIT 1000` |
| f15 | filter_group | How many experiment customers made no purchases before the campaign? | table_not_allowed | `SELECT count(*) AS no_purchase_customers FROM analysis.experiment_units WHERE has_purchases = FALSE` |
| j03 | join_multi | What is the purchase rate by quadrant and treatment group on the test split? | wrong result | `SELECT quadrant, ROUND(AVG(CASE WHEN treatment_flg = 1 THEN target END), 4) AS conv_t, ROUND(AVG(CASE WHEN treatment_flg = 0 THEN target END), 4) AS conv_c, COU` |
