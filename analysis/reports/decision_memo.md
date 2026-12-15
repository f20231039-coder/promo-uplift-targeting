# Decision memo: who should get the next promo SMS?

**To:** Head of CRM / Growth · **From:** Analytics · **Data:** X5 RetailHero randomized SMS campaign (200,039 customers, 2019)

**Decision needed:** Do we keep sending the promo SMS to everyone, or only to the customers it actually persuades?

**Recommendation:** Send the next campaign to the **top 35% of customers by predicted uplift**
(at the base-case cost of ₽2.84 per SMS). If SMS gets more expensive, cut to the top 10%. If it gets cheaper (₽1.42), message most customers: the top 75% by uplift (₽132.6k per 100k on test); at that cost texting everyone did about as well (₽141.8k), so a blanket send is also fine.
Before full rollout, confirm it with the validation test below.

## Why

1. **The SMS works, but only a little on average.** 63.7% of customers who got it bought, vs 60.3% of those who did not:
   **+3.3 pp** (95% CI +2.9 to +3.7), or about **33 extra buyers per 1,000 messages**. The test was run correctly
   (50/50 split, SRM p = 0.86, groups balanced on all 15 pre-campaign measures).
2. **The extra buyers are concentrated.** On customers the model never saw, the top 10% by predicted uplift bought
   **+10.4 pp** more when messaged, and the top 30% **+5.6 pp**. The rest respond at only about +1 to +4 pp.
   Persuadable customers are older (average age 53 vs 47 for "sure things"), use promo points much more
   (31% of their points spent are promo points vs 6%) and shop less often (10 vs 32 visits).
3. **Targeting turns a break-even campaign into a profitable one.** Per 100,000 customers, at ₽2.84 per SMS:

| Strategy | Profit (₽, original) |
|---|---|
| Send to everyone | about ₽0 (break-even) |
| Top 10% of "likely buyers" (classic targeting) | **−₽20k** |
| **Top 35% by predicted uplift (recommended)** | **+₽42.6k** |

At ₽5.68 per SMS, targeting the top 10% earns **+₽32k** while sending to everyone loses **₽284k**.
"Likely buyers" lose money because they would have bought anyway.

## Risks and assumptions

- **SMS cost and margin are assumptions** (base case: 20% margin on the average ₽427 receipt; SMS ₽1.42 / 2.84 / 5.68).
  The base-case SMS cost is set where sending to everyone just breaks even. The dashboard's what-if page shows how the
  recommendation moves (from 5% to 95% targeted across the margin × cost grid).
- Effects come from **one 2019 campaign** at a Russian grocery chain (money in ₽, original); they may differ elsewhere.
- The five uplift models tie statistically. The choice of model matters less than targeting *by uplift* rather than by likelihood to buy.
- We found **no customers the SMS puts off**: even the model's predicted "sleeping dogs" bought more when messaged.

## Next step

Run the 3-arm validation test in `analysis/reports/next_experiment_plan.md`: **policy top-35%** vs **random 35%** vs **no SMS**.
It needs about **129,000 customers per arm** (with CUPED) for one campaign cycle.
If the full base is not available, use the cheaper score-stratified holdout in the same plan
(about 1,700 customers per cell to confirm the top segment's lift).
