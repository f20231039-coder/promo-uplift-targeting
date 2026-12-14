# Power BI build guide: "Who Needs the Nudge?"

About an hour of clicking. Everything here is free: **Power BI Desktop** (no Pro licence, no "Publish to web").
The deliverable is `dashboard/nudge.pbix` plus four screenshots in `dashboard/screenshots/`.
If you prefer Tableau Public (also free), the same tables and visuals apply; see the last section.

## 0. Before you start

1. Install Power BI Desktop from the Microsoft Store (free).
2. From the repo root, refresh the data: `uv run python -m nudge.export`
   This writes 14 tables to `dashboard/data/` as both `.parquet` and `.csv`.
3. Takeaway titles in this guide use the real numbers from the pipeline run recorded in `MEMORY.md` (Results).
   If you re-run the pipeline, update the titles from `agg_experiment_summary`, `agg_model_comparison`
   and `agg_profit_curve`.

## 1. Load the data

*Home → Get data → Parquet* (or *Text/CSV*), one file at a time, from `dashboard/data/`:

| Table | Grain | Used on |
|---|---|---|
| `fact_customer_scores` | one row per experiment customer | 3, 4 |
| `dim_customer` | one row per customer (all 400k) | 2, 4 |
| `agg_experiment_summary` | one row | 1 |
| `agg_balance` | one row per balance feature | 1 |
| `agg_segments` | segment variable × level | 2 |
| `agg_model_comparison` | model × split | 3 |
| `agg_qini_curves` | model × split × share | 3 |
| `agg_deciles` | model × split × decile | 3 |
| `agg_profit_curve` | split × strategy × cost level × share | 4 |
| `agg_sensitivity` | margin × SMS cost level | 4 |
| `agg_quadrant_profiles` | quadrant | 4 |
| `agg_shap` | feature | 3 |
| `agg_power` | MDE × CUPED on/off | (optional appendix page) |
| `agg_policy_recommendation` | one row per SMS cost level | 4 |

**Model view:** relate `fact_customer_scores[client_id]` → `dim_customer[client_id]` (many-to-one, single direction).
All `agg_*` tables stay unrelated (they are pre-aggregated).

**Report filters:** on Pages 3 and 4 set a page filter `split = "test"` on every table that has a `split` column,
so all reported numbers come from the untouched test split.

## 2. Theme and labels

| Role | Colour |
|---|---|
| Treatment (SMS) | teal `#1B9E9E` |
| Control | grey `#9E9E9E` |
| Persuadables | green `#2E9E4F` |
| Sleeping dogs | red `#D64541` |
| Sure things / lost causes | light grey `#C8C8C8` / dark grey `#6B6B6B` |

- Light theme (*View → Themes → Default*), then set the colours above per visual.
- Every money axis or card says **"₽ (original)"**. Every SMS cost or margin input says **"assumption"**.
- Every page title states the takeaway (a sentence), not a topic.

## Page 1: Campaign readout

Title: **"The SMS campaign worked: +3.3 pp more customers bought, and the test was run correctly."**

Top row, four cards (source `agg_experiment_summary`):

| Card | Field | Format |
|---|---|---|
| Lift (pp) | `ate` × 100 | 0.00 "pp" |
| Relative lift | `rel_lift` | 0.0 % |
| SRM check | `srm_p` | show "✓ p = 0.86" via a measure: `SRM = IF(MAX(agg_experiment_summary[srm_p]) > 0.01, "✓ p = " & FORMAT(MAX(agg_experiment_summary[srm_p]), "0.00"), "✗ check")` |
| CUPED variance ↓ | `variance_reduction` | 0.0 % |

Middle left: **clustered column chart**, "Purchase rate, control vs SMS". Make a two-row helper table:
*Modeling → New table*:

```DAX
ConvTC =
DATATABLE ( "Group", STRING, "Order", INTEGER, { { "Control", 1 }, { "SMS", 2 } } )
```

Measure: `Conversion = IF(SELECTEDVALUE(ConvTC[Group]) = "SMS", MAX(agg_experiment_summary[conv_t]), MAX(agg_experiment_summary[conv_c]))`.
Colours: Control grey, SMS teal. Add error bars (*Analytics pane → Error bars*) using ±1.96 × √(p(1−p)/n), as measures.

Middle right: **scatter chart**, "Covariate balance (SMD)", from `agg_balance`: X = `smd`, Y = `feature`.
Add constant lines at −0.1 and +0.1 (*Analytics → X-axis constant line*). Colour by `flagged` (teal false / red true).

Bottom: **text box** with the takeaway (from `MEMORY.md` Results):
"33 extra purchasing customers per 1,000 SMS (63.7% vs 60.3% bought; 95% CI +2.9 to +3.7 pp). Groups were balanced (all |SMD| < 0.01, SRM p = 0.86), so the lift is causal."

## Page 2: Who responds (segments)

Title: **"The SMS works best on older, light and promo-point customers (+4.5 to +6.3 pp) and moves frequent shoppers least (+1.3 pp)."**
(Check this wording against `agg_segments` after every re-run.)

- **Slicer**: `agg_segments[segment_var]` (single select, default `frequency_bucket`).
- **Bar chart**: Y = `segment`, X = `lift` (format as %), sorted by `lift` descending, teal bars.
  Error bars from `ci_low` / `ci_high` (*Analytics → Error bars → Upper/Lower bound*).
- **Small multiples / clustered bar**: Y = `segment`, values `conv_c` (grey) and `conv_t` (teal).
- **Table**: `segment`, `n_t`, `n_c`, `lift`, `ci_low`, `ci_high`, `p_adj`, `significant`.
- Footnote text box: "p-values adjusted for multiple comparisons (Benjamini–Hochberg)."

## Page 3: Uplift model performance (test split)

Title: **"The model finds the persuadable customers: the top 10% show +10.4 pp lift and the top 30% +5.6 pp, vs +3.3 pp on average."**

Subtitle text box: "All five learners beat random and tie with each other; the classic 'likely buyer' model does not find persuadable customers. Test split, scored once."

- **Line chart** "Qini curve": `agg_qini_curves`, X = `share`, Y = `qini`, Legend = `model`.
  Page filter `split = "test"`; keep models `s, t, ct, x, forest, random`. Random = dashed grey.
- **Clustered column** "Observed uplift by predicted-uplift decile": `agg_deciles`, X = `decile`, Y = `uplift`,
  filter `model` = best model (`agg_model_comparison[is_best] = TRUE`). Expect the top bar (top 10%) to stand well above the rest; the other deciles are roughly flat, not a smooth fall.
- **Table** "Model comparison": `agg_model_comparison` filtered to `split = "test"`: `model`, `qini_auc`,
  `qini_ci_low`, `qini_ci_high`, `uplift_at_30`, `beats_random`. Conditional format `is_best` rows bold.
- **Bar chart** "What drives response": `agg_shap`, Y = `feature` (top 10), X = `mean_abs_shap`.

## Page 4: Targeting decision (the "what-if" page)

Title: **"At ₽2.84 per SMS (assumed), send to the top 35% by predicted uplift: +₽42.6k per 100k customers, while sending to everyone only breaks even."**

**What-if parameters** (*Modeling → New parameter → Numeric range*):

| Parameter | Min | Max | Step | Default |
|---|---|---|---|---|
| Margin (assumption) | 0.15 | 0.30 | 0.05 | 0.20 |
| SMS cost ₽ (assumption) | 0 | 3 × the `high` cost in `config.yaml` | 0.01 | the `mid` cost |
| Budget (messages per 100k customers) | 0 | 100000 | 5000 | 100000 |

**Profit measure** (recomputes the curve live from the stored incremental purchasers):

```DAX
Profit (₽ original) =
VAR margin = [Margin (assumption) Value]
VAR cost   = [SMS cost ₽ (assumption) Value]
VAR basket = MAX ( agg_experiment_summary[avg_basket_value] )
RETURN
    SUMX (
        agg_profit_curve,
        agg_profit_curve[incr_purchasers] * basket * margin
            - agg_profit_curve[n_targeted] * cost
    )
```

Filter `agg_profit_curve` to `split = "test"` and `sms_cost_level = "mid"` (the incremental purchasers do not depend on
cost; this just avoids triple-counting).

```DAX
Within budget = IF ( MAX ( agg_profit_curve[n_targeted] ) <= [Budget (messages per 100k customers) Value], 1, 0 )
```

- **Line chart** "Profit vs share targeted": X = `share`, Y = `Profit (₽ original)`, Legend = `strategy`
  (`uplift` teal, `response` dark grey, `random` light grey dashed; `send_all` as a single marker at 100%).
  Visual filter `Within budget = 1`.
- **Card** "Recommended share (chosen on CV data)" from `agg_policy_recommendation`, filtered to the cost level shown:
  `Recommended share = MAX ( agg_policy_recommendation[share] )`. Do **not** compute the best share from the test curve; that would choose on test.
  For the live what-if, an exploratory card may compute the best share on the CV curve (`agg_profit_curve[split] = "cv"`):
  `Best share (what-if, CV) = MAXX ( TOPN ( 1, FILTER ( agg_profit_curve, agg_profit_curve[strategy] = "uplift" && agg_profit_curve[split] = "cv" && agg_profit_curve[sms_cost_level] = "mid" && [Within budget] = 1 ), [Profit (₽ original)], DESC ), agg_profit_curve[share] )`
- **Donut** "Customer quadrants": `agg_quadrant_profiles`, Legend = `quadrant`, Values = `n`
  (persuadable green, sleeping_dog red, sure_thing light grey, lost_cause dark grey).
- **Table** "Quadrant profiles": `quadrant`, `n`, `observed_uplift`, `age_clean`, `txn_count`, `avg_basket`,
  `days_since_last_txn`, `express_points_spent_share`.
- **Matrix** "Sensitivity": `agg_sensitivity`, rows `margin`, columns `sms_cost_level`, values `best_share`
  (conditional formatting colour scale).
- Footnote: "SMS cost and margin are assumptions, not data. Profit per 100,000 customers, ₽ (original, 2019).
  Incremental buyers are observed on the test split."

## 3. Screenshots

*File → Export → Export to PDF* is fine, but for the README take four PNG screenshots (Win+Shift+S) at 1600 px wide:
`dashboard/screenshots/1_readout.png`, `2_segments.png`, `3_models.png`, `4_decision.png`. Save the report as `dashboard/nudge.pbix`.

## Tableau Public fallback (free)

Connect to the same CSVs (Tableau Public reads text files). Pages become four dashboards; what-if parameters become
Tableau parameters with a calculated field mirroring the DAX `Profit` measure. Publish to your free Tableau Public
profile and put the link in the README.
