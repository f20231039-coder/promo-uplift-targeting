# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
- **Primary: recruiters and hiring managers** screening for general IT and analyst roles (no single specialty). They meet the work through README screenshots and a 2-minute demo video, usually in under a minute, often without technical depth in causal inference.
- **Secondary: technical interviewers** who open the repo after the screen and check that the claims hold up (method, honest evaluation, code quality).
- **In-product persona** (who the app is written for): a CRM / growth manager deciding who should receive the next promo SMS, and asking the data plain-English questions.

## Product Purpose
"Who Needs the Nudge?" is a portfolio project that analyzes a real randomized SMS promo experiment (X5 RetailHero, 200,039 customers) and answers: did the campaign work, which customers does it actually persuade, and who should get the next one. The web app tells that story in one place and lets the viewer ask the data questions in plain English. Success: a recruiter understands the business result and sees end-to-end skill (SQL pipeline → statistics → ML → decision → guarded AI tool → web app) within one screen-length skim or one demo-video watch.

## Positioning
Most uplift or churn portfolio projects use synthetic or toy data and stop at a model score. This one uses a real randomized experiment, validates it before modeling, reports every model result on an untouched test split, turns scores into a costed targeting decision, and adds a Text-to-SQL agent whose safety is measured (15/15 attacks stopped) rather than claimed.

## Operating Context
- Runs locally only (`make ask`: FastAPI agent on :8000 + Next.js on :3000). It is never publicly hosted; screens are captured as stills and in a demo video, so every screen must read clearly as a static image at README width.
- Two pages: a **story/overview page** (problem → experiment result → who responds → targeting decision and profit → four quadrants → method/trust) leading into the **Ask tool** (question → plain-English answer + the SQL used + result table, with blocked/refused states).
- Data for the story page comes from the pipeline's exported tables (`dashboard/data/*.csv|parquet`, `analysis.*` in DuckDB); numbers are never typed in by hand.

## Capabilities and Constraints
- Stack (existing): Next.js 16.5 App Router + React 19 + Tailwind CSS 4 on Node 24 + npm, in `web/`. Agent API: FastAPI (`nudge.sql_agent.api`), LLM = Gemini free tier.
- Terminology: lift / uplift (percentage points, "pp"), treatment = got the SMS, control = did not, persuadables / sure things / lost causes / sleeping dogs, Qini, targeting share.
- Money is roubles from 2018–2019, always labelled "₽ (original)". SMS cost and margin are **assumptions** and must be labelled as such wherever profit appears.
- ₹0 tooling: free and open-source only.
- Must never show individual customer IDs.

## Evidence on Hand
- Readout: +3.32 pp purchase rate (95% CI 2.90–3.75), 63.7% vs 60.3%, ~33 extra buyers per 1,000 SMS; SRM p = 0.86; CUPED −13.7% variance.
- Segments: promo-points users +6.3 pp, age 65+ +5.9 pp, most frequent shoppers +1.3 pp (BH-corrected).
- Models: top 10% by predicted uplift +10.4 pp observed; top 30% captures ~50% of incremental purchases; all 5 learners beat random; the "likely buyer" model does not.
- Policy (assumed ₹/₽ costs): top 35% → +₽42.6k per 100k customers vs break-even for send-to-all; −₽20k for likely-buyer targeting.
- Quadrants (test): persuadables 29% (+5.4 pp), sure things 42%, lost causes 25%, sleeping dogs 3.9% (still +4.3 pp observed — no harm found).
- Agent eval: 97.5% execution accuracy (40 gold questions), 15/15 attacks stopped, 0/45 false blocks.
- Assets: `docs/lineage.png`, `reports/decision_memo.pdf`, notebooks, `reports/sqlagent_eval.md`. No logo, testimonials or employer endorsements exist; none may be invented.

## Product Principles
1. **The decision first.** Lead with what to do and what it is worth; method supports it, never buries it.
2. **Every number is traceable.** Each figure comes from a pipeline table and can be checked in the repo; assumptions are labelled in place.
3. **Honesty is the differentiator.** Show where the result is weak (e.g. models tie, sleeping dogs not actually harmed) rather than hiding it.
4. **Readable as a still.** A recruiter skimming a screenshot must get the point without interacting.
5. **Show the SQL.** The Ask tool always shows the query behind an answer.

## Accessibility & Inclusion
WCAG 2.2 AA contrast and keyboard access; numbers and charts must not rely on colour alone (treatment/control and quadrant colours also carry labels).
