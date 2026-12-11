import numpy as np
import pandas as pd
import pytest

from nudge.policy import (
    assign_quadrant,
    best_share,
    profit_curve,
    recommend,
    sensitivity_grid,
    strategy_curves,
)
from tests.sim import sim as _sim


@pytest.fixture
def sim():
    x, t, y = _sim()
    return y, t, x


def test_profit_zero_at_zero_share(sim):
    c = profit_curve(*sim, 100, 0.2, 1.0, 100_000)
    assert c.iloc[0].share == 0 and c.iloc[0].profit == 0
    assert len(c) == 21


def test_budget_respected(sim):
    c = profit_curve(*sim, 100, 0.2, 1.0, 100_000)
    s, _ = best_share(c, max_messages=30_000)
    assert s * 100_000 <= 30_000


def test_free_sms_positive_uplift_targets_everyone():
    rng = np.random.default_rng(0)
    n = 20_000
    t = rng.integers(0, 2, n)
    score = rng.random(n)
    y = t.copy()  # uplift exactly 1 in every slice
    assert best_share(profit_curve(y, t, score, 100, 0.2, 0.0, 100_000))[0] == 1.0


def test_recommend_uses_valid_curve():
    valid = pd.DataFrame({"share": [0, 0.3, 1], "n_targeted": [0, 3, 10], "profit": [0, 5, 1]})
    test = pd.DataFrame({"share": [0, 0.3, 1], "n_targeted": [0, 3, 10], "profit": [0, 2, 9]})
    r = recommend(valid, test)
    assert r["share"] == 0.3 and r["profit_test"] == 2 and r["profit_send_all_test"] == 9


def test_strategy_curves_has_all_strategies(sim):
    y, t, x = sim
    rnd = np.random.default_rng(1).random(len(x))
    c = strategy_curves(y, t, {"uplift": x, "response": rnd}, avg_basket=100, margin=0.2, sms_cost=1.0,
                        population=100_000)
    assert set(c.strategy) == {"uplift", "response", "random", "send_all"}
    rand = c[c.strategy == "random"].set_index("share")
    send_all = c[c.strategy == "send_all"]
    assert len(send_all) == 1 and send_all.share.iloc[0] == 1.0
    assert send_all.profit.iloc[0] == pytest.approx(rand.loc[1.0, "profit"])
    up = c[c.strategy == "uplift"].set_index("share")
    assert up.loc[0.5, "profit"] > rand.loc[0.5, "profit"]


def test_sensitivity_grid_shape(sim):
    g = sensitivity_grid(*sim, avg_basket=100, margins=[0.15, 0.3], sms_costs={"low": 0.5, "high": 5.0},
                         population=100_000)
    assert len(g) == 4
    assert set(g.columns) >= {"margin", "sms_cost_level", "sms_cost", "best_share", "best_profit", "profit_send_all"}


def test_quadrants():
    q = assign_quadrant(np.array([0.2, -0.2, 0, 0]), np.array([0.5, 0.5, 0.9, 0.1]), 0.1, -0.1, 0.5)
    assert list(q) == ["persuadable", "sleeping_dog", "sure_thing", "lost_cause"]
