# PRD: Who Needs the Nudge? (Promo Uplift Targeting)

## 1. Problem
Swiggy, Zomato, Blinkit, Zepto and Flipkart spend heavily on promotional messages and discounts. Standard targeting picks customers most likely to buy, but those are often the people who would have bought **without** the promo. The real question is causal: **whose behavior does the promo change?**

A model that predicts "who will buy" can't answer this. You need a randomized experiment and uplift (treatment-effect) modeling.

## 2. Who this is for (personas)
| Persona | Need |
|---|---|
| **Growth / CRM marketing manager** | "Who should get the next campaign, and what's the ROI?" |
| **Product analyst** | "Was the experiment valid? What was the true lift?" |
| **Finance** | "How much promo spend is wasted on sure-thing customers?" |
| **Hiring manager (real audience)** | Evidence the candidate can do SQL at scale, run experiment analysis properly, think causally and write a business recommendation |

## 3. Goals
1. **SQL feature layer:** turn 45.8M raw transactions into a clean customer feature table with dbt models.
2. **Experiment readout:** validate randomization (SRM, covariate balance), estimate the average lift with CIs, apply CUPED.
3. **Heterogeneity:** show which segments respond (simple segment analysis before ML).
4. **Uplift models:** rank customers by predicted incremental effect; evaluate with Qini/uplift curves.
5. **Targeting policy:** budget-constrained "who to send to" with profit under explicit cost assumptions.
6. **Next experiment design:** power calculation and a pre-registered plan.
7. **Communicate:** BI dashboard + one-page decision memo for a marketing head.
8. **Add-on: Text-to-SQL agent with guardrails** so non-technical users can query the marts safely, with measured accuracy and safety.

## 4. Non-goals
- No synthetic data. Treatment, outcome and purchases are all real.
- No claims about discount *size*: the real treatment is an advertising SMS, not a coupon with a known value. The project is framed as "promo communication targeting" (SMS / push / coupon), which is how the same method is used at Indian apps.
- No real-time serving or model deployment.
- `uplift_test.csv` has no labels, so it is **not** used for evaluation.

## 5. Functional requirements
| ID | Requirement | Priority |
|---|---|---|
| F1 | Reproducible download of all X5 tables (`make data`) | Must |
| F2 | dbt project (dbt-duckdb): staging → intermediate → mart models, with tests (unique, not_null, relationships) | Must |
| F3 | Customer feature mart from **pre-campaign** purchases only (RFM, basket, categories, loyalty points, own-brand share, time features) | Must |
| F4 | SRM chi-square test + covariate balance table (standardized mean differences) | Must |
| F5 | ATE with 95% CI (difference in proportions + bootstrap) | Must |
| F6 | CUPED-adjusted ATE using pre-period covariate(s); report variance reduction | Must |
| F7 | Segment-level lift (age band, recency, frequency, loyalty-redeem status) with CIs | Must |
| F8 | Uplift models: S-learner, T-learner, class transformation, X-learner; uplift random forest or causal forest | Must (≥4) |
| F9 | Evaluation: Qini AUC, uplift@30% (the original competition metric), uplift by decile on a held-out test split | Must |
| F10 | Four-quadrant segmentation (persuadables, sure things, lost causes, sleeping dogs) | Must |
| F11 | Targeting policy + profit curve under configurable SMS cost and margin; sensitivity | Must |
| F12 | Power analysis + experiment plan for the next campaign | Must |
| F13 | Dashboard (Power BI or Tableau Public) with 4 pages per DESIGN.md | Must |
| F14 | Decision memo (1 page) | Must |
| F15 | SHAP / feature importance on uplift model for "who responds and why" | Should |
| F16 | Robustness check of methods on Hillstrom dataset | Could |
| F17 | **Text-to-SQL agent** (LangGraph): question → schema context from dbt `_marts.yml` → SQL → validate → execute → explain; bounded self-correction (max 2 retries) | Should |
| F18 | **Safety layers:** read-only DuckDB connection; sqlglot parse with SELECT-only rule; table/column allowlist (marts only); auto `LIMIT` + query timeout; sensitive-column masking (e.g. client_id); refusal for out-of-scope questions | Should (with F17) |
| F19 | **Text-to-SQL evaluation:** 50 hand-written questions with gold SQL/results → execution accuracy; 15 unsafe/injection questions → block rate; false-block count on normal questions | Should (with F17) |

## 6. Success metrics
| Metric | Target |
|---|---|
| dbt tests | 100% passing |
| Experiment checks | SRM p-value and balance table reported |
| Best model Qini AUC | Beats random and the S-learner baseline on test split |
| Uplift@30% | Reported vs random targeting |
| Policy | Profit curve shows optimal targeting share under stated assumptions |
| Memo | A marketing head can make a decision from it in 2 minutes |
| Text-to-SQL (add-on) | Execution accuracy reported (aim ≥ 80%); 100% of unsafe queries blocked; false blocks reported |

## 7. Assumptions (must be stated in outputs)
- Cost per SMS and gross margin per purchase are **not in the data**: parameters in `config.yaml` (default margin = 20–25% of average basket from real `purchase_sum`; SMS cost a configurable small value), with sensitivity analysis.
- Outcome is binary (purchase after communication); no post-campaign revenue is available, so profit uses average historical basket value from pre-campaign data.
- Results generalize as a **method**; exact effect sizes are specific to X5's 2019 customers.

## 8. Risks
| Risk | Mitigation |
|---|---|
| 45.8M purchase rows | DuckDB handles it locally; dbt incremental not needed |
| Leakage from post-communication data | Use only purchases table (pre-communication by definition); assert max transaction date |
| Small true uplift → noisy models | Use honest CIs, compare against random, avoid over-claiming |
| Dirty `age` values | Clean in staging with documented rules |
| Power BI Desktop is Windows-only | Tableau Public or Looker Studio as alternatives; same data model |

## 9. Deliverables
1. GitHub repo (dbt + Python)
2. Published dashboard (Power BI file + screenshots, or Tableau Public link)
3. Decision memo (`analysis/reports/decision_memo.md` + PDF)
4. Experiment plan (`analysis/reports/next_experiment_plan.md`)
5. README with findings
