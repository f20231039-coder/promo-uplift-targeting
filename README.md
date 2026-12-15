# Who Needs the Nudge? Promo Campaign Targeting with Uplift Modeling

**[Live site](https://promo-uplift-targeting.vercel.app)** (ask the data in plain English) ·
**[Watch the 1-minute demo](https://github.com/f20231039-coder/promo-uplift-targeting/releases/download/v1.0/demo.webm)** ·
[Release v1.0](https://github.com/f20231039-coder/promo-uplift-targeting/releases/tag/v1.0)

> Quick-commerce and food-delivery apps send promo SMS, push notifications and coupons to millions of users.
> Many of those users would have ordered anyway, so the money spent on them is wasted.
> This project analyzes a **real randomized campaign** and finds the customers the promo actually changes.

**At a glance**
- **The SMS worked:** +3.32 pp purchase rate (95% CI 2.90–3.75) across 200,039 customers in a randomized test.
- **Target, don't blast:** texting the top 35% by uplift earns **+₽42.6k per 100k customers**; texting everyone loses ₽213
  (held-out test set; SMS cost and margin are stated assumptions).
- **Ask it in plain English:** a guarded Text-to-SQL agent answers questions about the campaign, **92.5% accurate**,
  15/15 unsafe requests stopped, customer IDs never shown.
- **Stack:** SQL (DuckDB + dbt) · Python (statsmodels, CausalML, LightGBM) · Power BI · LangGraph · FastAPI · Next.js

**Data:** X5 RetailHero, released by X5 Group (a large Russian grocery retailer that also runs online grocery and fast-delivery services) for a 2019 public uplift-modeling competition. It contains a real randomized advertising-SMS experiment: 200,039 labeled customers split ~50/50 into treatment and control, plus 400k customer profiles, 45.8M rows of pre-campaign purchase history and a 43k-item product catalog.

![The story page: headline result, key numbers and the Ask card](docs/media/01-hero.png)

| Ask the data (live agent) | The decision |
|---|---|
| ![Ask the data](docs/media/02-ask.png) | ![Profit by share messaged](docs/media/03-decision.png) |
| **Four kinds of customer** | **How it's built** |
| ![Customer types](docs/media/04-customers.png) | ![How it's built](docs/media/05-built.png) |

**Power BI dashboard** (one page, SMS-cost slicer drives the profit curve and the recommendation):
`analysis/dashboard/powerbi/NudgeDashboard.pbix`, generated as a Power BI project by `uv run python analysis/dashboard/powerbi/build_pbip.py`
from the aggregate tables `uv run python -m nudge.export` writes to `analysis/dashboard/data/` (no customer-level rows).

![Power BI dashboard](docs/media/06-powerbi.jpg)

The [captioned demo video](https://github.com/f20231039-coder/promo-uplift-targeting/releases/download/v1.0/demo.webm) is attached to [release v1.0](https://github.com/f20231039-coder/promo-uplift-targeting/releases/tag/v1.0); re-record it with `cd web && npm run demo` (needs `make ask` running).

## Key questions
1. Did the campaign work overall, and was the experiment run correctly?
2. Which customers does the promo actually persuade, which would buy anyway, and which does it put off?
3. Who should receive the next campaign under a fixed budget, and how much more incremental revenue does that bring than sending to everyone?
4. How should the next experiment be designed?
5. **Ask the campaign data (optional add-on):** can a marketing manager ask questions in plain English and get correct, safe SQL answers?

## Add-on: "Ask the campaign data" (Text-to-SQL agent with guardrails)
A LangGraph agent that turns questions like *"Which age band had the highest lift?"* into SQL over the dbt marts, runs it safely and explains the result. Safety layers: read-only connection with file access off, SQL parser check (SELECT only), table allowlist, a rule that customer IDs can only be counted, automatic row limit and timeout, output masking, bounded self-correction (max 2 retries) and injection tests. Measured on 50 hand-written questions with known answers plus 15 attacks. LLM: Gemini free tier by default (key in a git-ignored `.env`, see `.env.example`); local Ollama or Amazon Bedrock also supported. Try it on the **[live site](https://promo-uplift-targeting.vercel.app)** (free Gemini with a capped Bedrock backup, 10 questions an hour), or run `make ask` and open http://localhost:3000. The page lets you pick the model per question: **Auto** (free Gemini, switching to the paid Bedrock model only if Gemini fails), Gemini, or Bedrock.

## Results
All numbers come from the pipeline (`analysis.*` tables). Model and targeting choices were made by cross-validation on
train+valid; **test numbers were computed once on 40,009 held-out customers.** Money is ₽ (original, 2019).
SMS cost and margin are **assumptions**.

- **The campaign worked, and the test was valid:** **+3.32 pp** purchase rate (95% CI 2.90–3.75; 63.7% vs 60.3%),
  about 33 extra buyers per 1,000 SMS. SRM p = 0.86; all 15 pre-campaign features balanced (|SMD| < 0.01).
- **CUPED** with pre-period visits and basket size cut outcome variance by **13.7%**, so future tests need **~14% fewer customers**.
- **The effect is uneven:** +6.3 pp for promo-points users, +5.9 pp for customers aged 65+, but only +1.3 pp for the most frequent shoppers
  (95% CIs; segment p-values Benjamini–Hochberg-adjusted).
- **Uplift models find the persuadable customers:** the top **10%** by predicted uplift showed **+10.4 pp** (predicted 9.1 pp),
  and the top **30%** captured **~50%** of all incremental purchases. All five learners (S, T, X, class transformation, uplift forest)
  beat random and statistically tie; the classic "likely buyer" model does **not** find persuadables.
- **Targeting pays:** at a break-even SMS cost (₽2.84, assumption), sending to the top **35%** earns **+₽42.6k per 100k customers**,
  while sending to everyone only breaks even and targeting "likely buyers" loses ₽20k. At ₽5.68 per SMS, top-10% targeting earns
  +₽32k vs a −₽284k loss for blanket sending.
- **No evidence the SMS puts anyone off:** even the model's predicted "sleeping dogs" bought more when messaged.
- **Next test:** policy-top-35% vs random-35% vs no SMS needs ~129k customers per arm with CUPED
  ([plan](analysis/reports/next_experiment_plan.md)); a cheaper score-stratified holdout is included.
- **Text-to-SQL agent (add-on):** **92.5%** execution accuracy on 40 hand-checked questions, **15/15** unsafe requests stopped with 0 leaks, 1 false block in 45, on the free Gemini Flash-Lite tier. A paid 480B model on Amazon Bedrock (Qwen3-Coder) scored 95% with the same 15/15 safety, because safety comes from the guardrails, not the model ([comparison](analysis/reports/sqlagent_eval.md)).

Read the one-page **[decision memo](analysis/reports/decision_memo.md)** ([PDF](analysis/reports/decision_memo.pdf)) and
the notebooks ([EDA](analysis/notebooks/01_eda.ipynb) · [readout](analysis/notebooks/02_experiment_readout.ipynb) ·
[uplift & policy](analysis/notebooks/03_uplift_and_policy.ipynb)).

![dbt lineage](docs/lineage.png)

### Caveats
- The treatment is an **advertising SMS, not a discount of known value**; findings are about *who to message*.
- Money is roubles from 2018–2019, shown as ₽ (original). Nothing is converted or presented as Indian data.
- SMS cost and margin are not in the data; they are parameters with a sensitivity grid (`src/nudge/config.yaml`).
- The outcome is binary (bought or not); profit uses the average pre-campaign receipt (₽427).
- Results generalize as a **method**; exact effect sizes are specific to X5's 2019 customers.

## Run it
```bash
make setup     # env + deps
make data      # download X5 RetailHero
make build     # dbt models in DuckDB (SQL feature engineering)
make analyze   # readout, segments, uplift models (~30 min), evaluation (~60 min of bootstraps), policy, power
make export    # dashboard tables for Power BI / Tableau
make test      # unit tests + dbt tests (data tests: uv run pytest -m data)
make ask       # (add-on) Text-to-SQL agent UI
make sqleval   # (add-on) Text-to-SQL accuracy + safety evaluation
```

## Tech
SQL (DuckDB + dbt) · Python 3.11 · scipy / statsmodels · scikit-uplift · CausalML · LightGBM · Power BI ·
LangGraph · sqlglot · Gemini (free tier) with Amazon Bedrock as backup · FastAPI · Next.js 16 / React 19 / Tailwind 4 · Playwright

## Project structure
```
nudge_dbt/        dbt project: staging -> intermediate -> marts (features built in SQL)
src/nudge/        statistics, uplift models, targeting policy, exports; config.yaml holds the cost assumptions
  sql_agent/      Text-to-SQL agent: guardrails, LangGraph flow, FastAPI, evaluation set
tests/            pytest suite (statistics, models, policy, agent guardrails)
analysis/
  notebooks/      EDA, experiment readout, uplift and policy
  reports/        decision memo (md + pdf), next-experiment plan, agent evaluation
  dashboard/      Power BI dashboard (.pbix + project source)
web/              Next.js story page; api/index.py runs the agent as a Vercel Python function
docs/             PRD, data notes, architecture, method, screenshots
```

## Docs
[Product requirements](docs/PRD.md) · [Data](docs/DATA.md) · [Architecture](docs/ARCHITECTURE.md) · [Method & design](docs/DESIGN.md)

## Data credit
X5 Retail Group, RetailHero Uplift Modeling competition (ods.ai, 2019). Downloaded from the Hugging Face mirror `pytorch-lifestream/retailhero-uplift`.
