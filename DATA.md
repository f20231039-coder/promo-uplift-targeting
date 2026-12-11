# DATA: X5 RetailHero Uplift Dataset

## Source (real, publicly released)
| Item | Detail |
|---|---|
| Name | X5 RetailHero Uplift Modeling Dataset |
| Publisher | X5 Retail Group (Russian food retailer; formats include Pyaterochka, Perekrestok, online grocery and fast delivery) |
| Origin | RetailHero hackathon, winter 2019, hosted on ods.ai ("X5 Retail Hero: Uplift Modeling for Promotional Campaign") |
| Official page | https://ods.ai/competitions/x5-retailhero-uplift-modeling/data |
| Easiest access | `scikit-uplift`: `sklift.datasets.fetch_x5()` (clients, train, purchases) |
| Full mirror incl. products | Hugging Face: `pytorch-lifestream/retailhero-uplift` (clients, products, purchases, uplift_train, uplift_test) |
| Size | ~647 MB compressed, ~4.17 GB uncompressed (CSV) |
| License | Released for public competition/research use. Check the ods.ai page terms before any commercial use; credit X5 in README |

```python
from sklift.datasets import fetch_x5
ds = fetch_x5()
clients   = ds.data.clients     # 400,162 rows
train     = ds.data.train       # 200,039 rows (has treatment + target)
purchases = ds.data.purchases   # 45,786,568 rows
# products.csv: download from the Hugging Face mirror or ods.ai
```

## What the experiment was
X5 sent **advertising SMS messages** to encourage customers to shop. Customers in `uplift_train` were randomly assigned:
- `treatment_flg = 1`: received the SMS; `0`: did not (control)
- `target = 1`: made a purchase afterwards
- Treatment ratio ≈ 0.5; response (purchase) ratio ≈ 0.62
- The competition metric was **uplift@30%**: rank customers by predicted uplift, take the top 30%, compare treatment vs control conversion in that group.

## Tables and columns
**clients.csv** (400,162 rows)
| Column | Meaning |
|---|---|
| client_id | Customer key |
| first_issue_date | Date loyalty card was issued |
| first_redeem_date | Date of first loyalty point redemption (null if never) |
| age | Age (contains invalid values, clean in staging) |
| gender | U / F / M |

**uplift_train.csv** (200,039 rows): `client_id, treatment_flg, target`
**uplift_test.csv** (~200k rows): `client_id` only. **No labels; do not use for evaluation.**

**purchases.csv** (45,786,568 rows; one row per product line in a transaction, all **before** the communication)
| Column | Meaning |
|---|---|
| client_id | Customer key |
| transaction_id | Receipt/transaction key |
| transaction_datetime | Timestamp |
| regular_points_received / express_points_received | Loyalty points earned |
| regular_points_spent / express_points_spent | Loyalty points redeemed (express = promo points) |
| purchase_sum | Total transaction value (repeated on each line of the same transaction) |
| store_id | Store |
| product_id | Product key |
| product_quantity | Quantity of this product line |
| trn_sum_from_iss | Line value |
| trn_sum_from_red | Line value paid with points |

**products.csv** (~43k rows): product hierarchy and attributes (category levels, segment, brand, vendor, net weight, own-brand flag, alcohol flag). **Confirm exact column names on load and record them in MEMORY.md.**

## Validation checks (dbt tests + `tests/`)
1. `client_id` unique in clients and uplift_train; every train client exists in clients.
2. `treatment_flg`, `target` ∈ {0, 1}; no nulls.
3. Treatment share ≈ 0.5 → formal SRM chi-square test in analysis.
4. `purchase_sum` constant within a `transaction_id` (aggregate with `max`/`any_value`, not `sum`).
5. All `transaction_datetime` values before the campaign period. Record max date in MEMORY.md and use it as the "as-of" date for recency features.
6. Products join: share of purchase lines with a matching product_id.

## Known caveats (state in README)
- **Treatment is an SMS, not a discount of known size.** Frame findings as "promo communication targeting."
- **Currency is roubles, 2018–2019.** Report relative metrics; when showing money, label it as "₽ (original)" or as an index. Never convert to rupees and present as Indian data.
- **No costs in data:** SMS cost and margin are assumptions → sensitivity analysis.
- **Only binary outcome** after the campaign; no post-campaign spend.
- `age` has outliers; `first_redeem_date` null means never redeemed (a useful feature, not missing data).

## Optional robustness data
| Dataset | Access | Use |
|---|---|---|
| Hillstrom MineThatData email test (64,000 customers, real) | `sklift.datasets.fetch_hillstrom()` | Re-run uplift pipeline to show methods generalize |
| Criteo Uplift (13M rows, anonymized features) | `sklift.datasets.fetch_criteo()` | Scale test only. Features are anonymous, so no business story |
