# Next experiment plan: validate uplift targeting before rolling it out

**Status:** pre-registered plan, written before any new data is seen.
**Source numbers:** `analysis.experiment_summary`, `analysis.profit_curve`, `analysis.power`
(X5 RetailHero data, 2019; money in ₽ original; SMS cost and margin are assumptions).

## 1. Why another test

The 2019 campaign showed the SMS works on average: **+3.32 pp** purchase rate (95% CI 2.90–3.75 pp).
Our uplift model says the effect is concentrated. On held-out customers, the top 35% by predicted uplift showed
**+4.75 pp**, and the top 10% showed **+10.4 pp**.
Those numbers come from a model trained on past data. Before changing who gets the next campaign,
we should confirm, prospectively, that *targeting by the model* beats *sending to the same number of random customers*.

## 2. Hypothesis

H1: Sending the SMS to the top 35% of customers by predicted uplift produces more incremental purchasers than
sending it to a random 35% of customers.

H0: No difference in purchase rate between the policy arm and the random arm.

## 3. Design

| Item | Choice |
|---|---|
| Unit of randomization | Customer (loyalty-card holder) |
| Eligible population | Active loyalty customers scored by the frozen model (`models/uplift_s.joblib` + `uplift_x.joblib`, ensemble) |
| Arms (equal size) | **A. Policy:** SMS to customers in the model's top 35%, nothing to the rest · **B. Random:** SMS to a random 35%, nothing to the rest · **C. Control:** no SMS |
| Assignment | Randomize customers to A/B/C first, then apply each arm's sending rule inside the arm |
| Primary metric | Purchase rate (share of customers who buy in the campaign window), whole arm |
| Primary comparison | A vs B (does targeting beat random at equal message volume?) |
| Secondary | A vs C and B vs C (incremental purchasers per 1,000 customers); incremental profit per 100k customers under the stated cost assumptions; observed lift in A's top 10% / top 35% |
| Guardrails | SMS opt-out (unsubscribe) rate; complaints; purchase rate of A's *non-targeted* 65% must not fall below C's |
| Covariates for CUPED | Pre-period transaction count (all time and last 30 days) and average receipt; these are the same as the 2019 readout |

## 4. Sample size

Expected effect for A vs B at the whole-arm level:
0.35 × (4.75 pp − 3.32 pp) ≈ **0.50 pp**, at a base purchase rate of about 61.5%.
Two-sided α = 0.05, power = 0.80.

| Comparison | Effect | n per arm | n per arm with CUPED (−13.7% variance) |
|---|---|---|---|
| **A vs B (primary)** | 0.50 pp | 149,118 | **128,737** |
| A vs C | 1.66 pp | 13,503 | 11,658 |
| Generic MDE reference (base 60.3%) | 0.5 / 1 / 2 / 3 pp | 149,950 / 37,403 / 9,306 / 4,115 | 129,455 / 32,291 / 8,035 / 3,553 |

The primary comparison needs about **390k customers in total** (3 × 129k with CUPED). That is close to X5's full base
of about 400k loyalty clients. If that is not available, use the cheaper design in §7.

## 5. Duration and stopping rule

- One campaign cycle with the same outcome window as the 2019 campaign. The dataset does not state the window length,
  so the CRM team sets it before launch and writes it here.
- **No peeking.** The analysis runs once, after the window closes. If interim looks are needed, pre-register an
  O'Brien–Fleming alpha-spending plan before launch.
- Stop early only for guardrail breaches: opt-out rate in A or B more than double C's.

## 6. Analysis plan

1. SRM check (chi-square) on arm sizes; covariate balance (|SMD| < 0.1) on the pre-period features.
2. Primary: difference in purchase rate A − B with a 95% CI, CUPED-adjusted using the covariates above.
   Regression adjustment as a cross-check.
3. Secondary: A − C and B − C with CIs; incremental purchasers per 1,000 customers; profit under the
   `src/nudge/config.yaml` cost grid. Costs are always labelled as assumptions.
4. Model check: within arms A and B, observed lift by predicted-uplift decile (should fall from decile 1 to 10).
5. Decision rule: roll out policy targeting if the A − B lower confidence bound is above 0 and no guardrail is breached.
   Otherwise keep random targeting or sending to everyone, and retrain the model on the new data.

## 7. Cheaper alternative (if ~390k customers is not available)

Randomize everyone 50/50 to SMS vs no SMS (like 2019) and pre-register the model's top-35% / bottom-65% split as a
**stratum**. The primary metric becomes the lift *inside* the top-35% stratum vs the lift in the rest.
Detecting the top stratum's lift (~4.75 pp, base ~50%) alone needs only about 1,700 customers per cell.
The test that the top stratum responds more than the rest is larger, but still far below 390k.
This design validates the ranking, not the full policy economics.

## 8. Risks

- Effect sizes come from 2019 Russian grocery data; a new market or season may differ.
- The model was tuned on the same campaign it is evaluated against. The prospective test exists to remove that optimism.
- The 2019 data shows **no customers harmed by the SMS**. The model's predicted "sleeping dogs" had +4.3 pp observed lift.
  Excluding them is a cost decision, not a harm-avoidance one.
