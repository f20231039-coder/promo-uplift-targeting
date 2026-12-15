import nbformat as nbf
nb = nbf.v4.new_notebook()
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
 md("# 01 · EDA: the X5 customer base and the SMS experiment\nEvery number here comes from SQL on the dbt staging models in DuckDB (no pandas aggregation of purchases). Money is ₽ (original, 2018–2019)."),
 code("import matplotlib.pyplot as plt\nfrom nudge.eda import query\nTEAL, GREY = '#1b9e9e', '#9e9e9e'\nAS_OF = \"date '2019-03-19'\""),
 md("## Customer base"),
 code("query('''select count(*) clients, avg(has_redeemed::int) redeemed_share, avg((age_band = 'unknown')::int) unknown_age_share,\n  count(*) filter (where gender='F') f, count(*) filter (where gender='M') m, count(*) filter (where gender='U') u\nfrom staging.stg_clients''')"),
 code("ages = query(\"select age_band, count(*) n from staging.stg_clients group by 1 order by 1\")\nages.plot.bar(x='age_band', y='n', color=GREY, legend=False, title='Clients by age band'); ages"),
 code(f"tenure = query(f\"select date_diff('day', first_issue_date, {{AS_OF}}) as tenure_days from staging.stg_clients\")\ntenure.tenure_days.plot.hist(bins=40, color=GREY, title='Loyalty-card tenure (days at as-of date)'); tenure.describe().T"),
 md("## Purchase behaviour (pre-campaign)"),
 code("txn = query('''with t as (select client_id, transaction_id, max(purchase_sum) basket from staging.stg_purchases group by all)\nselect client_id, count(*) n_txn, avg(basket) avg_basket from t group by 1''')\ntxn.describe(percentiles=[.1,.25,.5,.75,.9]).T"),
 code("fig, ax = plt.subplots(1, 2, figsize=(11, 3.5))\ntxn.n_txn.clip(upper=80).plot.hist(bins=40, ax=ax[0], color=GREY, title='Transactions per client (clipped at 80)')\ntxn.avg_basket.clip(upper=3000).plot.hist(bins=40, ax=ax[1], color=GREY, title='Average basket, ₽ original (clipped)')"),
 code(f"query(f'''with t as (select client_id, max(transaction_datetime)::date d from staging.stg_purchases group by 1)\nselect quantile_cont(date_diff('day', d, {{AS_OF}}), [.1,.25,.5,.75,.9]) recency_days_quantiles from t''')"),
 code("cats = query('''select p.level_2, sum(s.trn_sum_from_iss) spend from staging.stg_purchases s join staging.stg_products p using (product_id) group by 1 order by 2 desc limit 15''')\ncats.plot.barh(x='level_2', y='spend', color=GREY, legend=False, title='Top 15 level_2 categories by spend').invert_yaxis()"),
 code("query('''with t as (select transaction_id, max(regular_points_spent) r, max(express_points_spent) e from staging.stg_purchases group by 1)\nselect avg((r < 0)::int) share_txn_with_regular_points_spent, avg((e < 0)::int) share_txn_with_express_points_spent from t''')"),
 md("Points spent are stored as negative numbers."),
 md("## Treatment vs control (raw)"),
 code("tc = query('select treatment_flg, count(*) n, avg(target) conversion from staging.stg_uplift_train group by 1 order by 1')\ntc.plot.bar(x='treatment_flg', y='conversion', color=[GREY, TEAL], legend=False, title='Raw conversion: control (0) vs SMS (1)', ylim=(0.5, 0.7)); tc"),
 md("## Bucket edges chosen from these distributions\n- **recency_bucket** (days since last transaction): `0-2`, `3-6`, `7-13`, `14+` (quartiles 2 / 5 / 10)\n- **frequency_bucket** (transactions): `1-7`, `8-15`, `16-30`, `31+` (quartiles 8 / 15 / 27)\n- **tenure_bucket** (card tenure): `<6m`, `6-12m`, `12-18m`, `18m+` (quartiles 272 / 488 / 606 days)"),
]
nb["cells"] = cells
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nbf.write(nb, "analysis/notebooks/01_eda.ipynb")
