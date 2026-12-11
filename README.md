# Who Needs the Nudge? Promo Campaign Targeting with Uplift Modeling

> Quick-commerce and food-delivery apps send promo SMS, push notifications and coupons to millions of users.
> Many of those users would have ordered anyway, so the money spent on them is wasted.
> This project analyzes a **real randomized campaign** and finds the customers the promo actually changes.

**Data:** X5 RetailHero, released by X5 Group (a large Russian grocery retailer that also runs online grocery and fast-delivery services) for a 2019 public uplift-modeling competition. It contains a real randomized advertising-SMS experiment: 200,039 labeled customers split ~50/50 into treatment and control, plus 400k customer profiles, 45.8M rows of pre-campaign purchase history and a 43k-item product catalog.

## Key questions
1. Did the campaign work overall, and was the experiment run correctly?
2. Which customers does the promo actually persuade, which would buy anyway, and which does it put off?
3. Who should receive the next campaign under a fixed budget, and how much more incremental revenue does that bring than sending to everyone?
4. How should the next experiment be designed?
5. **Ask the campaign data (optional add-on):** can a marketing manager ask questions in plain English and get correct, safe SQL answers?

## Add-on: "Ask the campaign data" (Text-to-SQL agent with guardrails)
A LangGraph agent that turns questions like *"Which age band had the highest lift?"* into SQL over the dbt marts, runs it safely and explains the result. Safety layers: read-only connection, SQL parser check (SELECT only), table allowlist, automatic row limit and timeout, sensitive-column masking, bounded self-correction and injection tests. Measured on 50 hand-written questions with known answers.

## Results
_To be filled with real numbers once the analysis is done. Template:_
- Overall campaign lift: **+X pp** conversion (95% CI [a, b]); experiment passed SRM and balance checks.
- CUPED reduced variance by **Y%**, so future tests need **Z%** fewer users.
- Targeting the top **30%** by predicted uplift captures **W%** of total incremental purchases.
- At equal budget, uplift targeting yields **N×** the incremental profit of blanket sending (under stated cost assumptions).
- Text-to-SQL agent: **A%** execution accuracy on 50 test questions; **B/B** unsafe queries blocked; **C** false blocks.

## Run it
```bash
make setup     # env + deps
make data      # download X5 RetailHero
make build     # dbt models in DuckDB (SQL feature engineering)
make analyze   # experiment analysis + uplift models + targeting policy
make export    # dashboard tables for Power BI / Tableau
make ask       # (add-on) Text-to-SQL agent UI
make sqleval   # (add-on) Text-to-SQL accuracy + safety evaluation
```

## Tech
SQL (DuckDB + dbt) · Python 3.11 · scipy / statsmodels · scikit-uplift · CausalML · LightGBM · Power BI (or Tableau Public) · Add-on: LangGraph · sqlglot · Ollama / free LLM API · FastAPI · Next.js (Node.js 26 LTS)

## Docs
[PRD](PRD.md) · [Data](DATA.md) · [Architecture](ARCHITECTURE.md) · [Design](DESIGN.md) · [Tasks](TASKS.md) · [Memory](MEMORY.md)

## Data credit
X5 Retail Group, RetailHero Uplift Modeling competition (ods.ai, 2019). Accessed via the scikit-uplift library / Hugging Face mirror.
