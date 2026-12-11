"""Targeting policy: profit curves, budget optimizer, sensitivity, quadrants.

Incremental purchasers come from *observed* treatment-vs-control conversion in the targeted slice,
not from model predictions. Money is in ₽ (original); margin and SMS cost are assumptions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _econ(share, uplift, avg_basket, margin, sms_cost, population) -> dict:
    n_targeted = share * population
    incr = uplift * n_targeted
    revenue = incr * avg_basket * margin
    cost = n_targeted * sms_cost
    return {"share": share, "n_targeted": n_targeted, "uplift_in_top": uplift, "incr_purchasers": incr,
            "revenue": revenue, "cost": cost, "profit": revenue - cost}


def profit_curve(y, t, score, avg_basket: float, margin: float, sms_cost: float, population: int,
                 n_shares: int = 21) -> pd.DataFrame:
    y, t = np.asarray(y, float), np.asarray(t).astype(int)
    order = np.argsort(-np.asarray(score, float), kind="stable")
    y, t = y[order], t[order]
    n_t, n_c = np.cumsum(t), np.cumsum(1 - t)
    y_t, y_c = np.cumsum(y * t), np.cumsum(y * (1 - t))
    rows = []
    for share in np.round(np.linspace(0, 1, n_shares), 6):
        if share == 0:
            rows.append(_econ(0.0, 0.0, avg_basket, margin, sms_cost, population))
            continue
        i = max(int(round(share * len(y))) - 1, 0)
        uplift = (y_t[i] / n_t[i] if n_t[i] else np.nan) - (y_c[i] / n_c[i] if n_c[i] else np.nan)
        rows.append(_econ(float(share), float(uplift), avg_basket, margin, sms_cost, population))
    return pd.DataFrame(rows)


def strategy_curves(y, t, scores: dict[str, np.ndarray], *, avg_basket: float, margin: float, sms_cost: float,
                    population: int, n_shares: int = 21) -> pd.DataFrame:
    econ = dict(avg_basket=avg_basket, margin=margin, sms_cost=sms_cost, population=population)
    parts = []
    for name, s in scores.items():
        parts.append(profit_curve(y, t, s, n_shares=n_shares, **econ).assign(strategy=name))
    y, t = np.asarray(y, float), np.asarray(t).astype(int)
    ate = y[t == 1].mean() - y[t == 0].mean()
    shares = np.round(np.linspace(0, 1, n_shares), 6)
    rand = pd.DataFrame([_econ(float(k), 0.0 if k == 0 else ate, **econ) for k in shares])
    parts.append(rand.assign(strategy="random"))
    parts.append(pd.DataFrame([_econ(1.0, ate, **econ)]).assign(strategy="send_all"))
    return pd.concat(parts, ignore_index=True)


def best_share(curve: pd.DataFrame, max_messages: int | None = None) -> tuple[float, float]:
    c = curve if max_messages is None else curve[curve.n_targeted <= max_messages + 1e-9]
    row = c.loc[c.profit.idxmax()]
    return float(row.share), float(row.profit)


def recommend(valid_curve: pd.DataFrame, test_curve: pd.DataFrame, max_messages: int | None = None) -> dict:
    """Pick the share on the validation curve; report its profit on the test curve."""
    share, _ = best_share(valid_curve, max_messages)
    test = test_curve.set_index(np.round(test_curve.share, 6))
    return {"share": share, "profit_test": float(test.loc[round(share, 6), "profit"]),
            "profit_send_all_test": float(test.loc[1.0, "profit"])}


def sensitivity_grid(y, t, score, *, avg_basket: float, margins: list[float], sms_costs: dict[str, float],
                     population: int) -> pd.DataFrame:
    rows = []
    for m in margins:
        for level, cost in sms_costs.items():
            c = profit_curve(y, t, score, avg_basket, m, cost, population)
            s, p = best_share(c)
            rows.append({"margin": m, "sms_cost_level": level, "sms_cost": cost, "best_share": s,
                         "best_profit": p, "profit_send_all": float(c.iloc[-1].profit)})
    return pd.DataFrame(rows)


def assign_quadrant(uplift: np.ndarray, p_control: np.ndarray, persuadable_cut: float, sleeping_dog_cut: float,
                    response_cut: float) -> np.ndarray:
    uplift, p_control = np.asarray(uplift, float), np.asarray(p_control, float)
    return np.select(
        [uplift >= persuadable_cut, (uplift <= sleeping_dog_cut) & (uplift < 0), p_control >= response_cut],
        ["persuadable", "sleeping_dog", "sure_thing"],
        default="lost_cause",
    )
