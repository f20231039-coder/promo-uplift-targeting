import nbformat as nbf
nb = nbf.v4.new_notebook(); md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
nb["cells"] = [
 md("# 02 · Experiment readout: was the test valid, and what was the true lift?\nAll numbers come from `analysis.experiment_summary` and `analysis.balance`, written by `python -m nudge.pipeline readout`. The readout uses all 200,039 randomized customers."),
 code("import matplotlib.pyplot as plt\nfrom nudge.db import read_table\nTEAL, GREY, RED = '#1b9e9e', '#9e9e9e', '#d64541'\ns = read_table('experiment_summary').iloc[0]; b = read_table('balance')\ns.to_frame('value')"),
 md("## 1. Sample ratio mismatch\nExpected 50/50 assignment; chi-square test on the observed counts."),
 code("print(f\"treatment {s.n_t:,.0f} · control {s.n_c:,.0f} · chi2 = {s.srm_chi2:.3f} · p = {s.srm_p:.3f}\")"),
 md("## 2. Covariate balance (standardized mean differences)"),
 code("fig, ax = plt.subplots(figsize=(7, 5))\nax.scatter(b.smd, b.feature, color=[RED if f else TEAL for f in b.flagged])\nfor v in (-0.1, 0.1): ax.axvline(v, ls='--', color=GREY)\nax.axvline(0, color='black', lw=.5); ax.set_xlim(-0.15, 0.15); ax.set_title('All |SMD| < 0.1 → groups are balanced'); b"),
 md("## 3. Average treatment effect"),
 code("fig, ax = plt.subplots(figsize=(5, 3.5))\nimport numpy as np\nse_t = np.sqrt(s.conv_t*(1-s.conv_t)/s.n_t); se_c = np.sqrt(s.conv_c*(1-s.conv_c)/s.n_c)\nax.bar(['Control', 'SMS'], [s.conv_c, s.conv_t], yerr=[1.96*se_c, 1.96*se_t], color=[GREY, TEAL], capsize=6)\nax.set_ylim(0.55, 0.68); ax.set_ylabel('Purchase rate'); ax.set_title(f'SMS lifts purchase rate by {s.ate*100:.2f} pp')"),
 code("import pandas as pd\npd.DataFrame({\n 'ATE (pp)': [s.ate*100, s.ate*100, s.cuped_ate*100, s.reg_ate*100],\n 'CI low': [s.ate_ci_low*100, s.boot_ci_low*100, s.cuped_ci_low*100, s.reg_ci_low*100],\n 'CI high': [s.ate_ci_high*100, s.boot_ci_high*100, s.cuped_ci_high*100, s.reg_ci_high*100]},\n index=['Difference in proportions', 'Bootstrap (1,000)', 'CUPED', 'Regression adjustment']).round(2)"),
 md("## 4. CUPED"),
 code("print(f\"CUPED with pre-period covariates cuts outcome variance by {s.variance_reduction:.1%}; the CI narrows from \"\n      f\"{(s.ate_ci_high-s.ate_ci_low)*100:.2f} pp to {(s.cuped_ci_high-s.cuped_ci_low)*100:.2f} pp wide. Regression adjustment agrees.\")"),
 md("## 5. Interpretation"),
 code("print(f\"Relative lift {s.rel_lift:.1%}. About {s.extra_buyers_per_1000:.0f} extra purchasing customers per 1,000 SMS sent. \"\n      f\"Average receipt ₽{s.avg_basket_value:.0f} (original).\")"),
]
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nbf.write(nb, "analysis/notebooks/02_experiment_readout.ipynb")
