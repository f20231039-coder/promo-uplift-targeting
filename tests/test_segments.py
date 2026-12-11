import numpy as np
import pandas as pd

from nudge.segments import all_segment_lifts, segment_lift


def _frame(seed=0):
    rng = np.random.default_rng(seed)
    n = 2_000
    t = np.tile([0, 1], n)
    seg = np.repeat(["A", "B"], n)
    p = np.where(seg == "A", 0.4 + 0.2 * t, 0.4)
    return pd.DataFrame({"seg": seg, "treatment_flg": t, "target": rng.binomial(1, p)})


def test_segment_with_real_lift_is_significant():
    out = all_segment_lifts(_frame(), ["seg"]).set_index("segment")
    assert out.loc["A", "significant"] and not out.loc["B", "significant"]
    assert out.loc["A", "lift"] > 0.1


def test_bh_adjusted_p_not_smaller():
    out = all_segment_lifts(_frame(), ["seg"])
    assert (out.p_adj >= out.p_value - 1e-12).all()


def test_level_without_control_gives_nan():
    df = pd.DataFrame({"seg": ["X"] * 10 + ["Y"] * 10, "treatment_flg": [1] * 10 + [0, 1] * 5,
                       "target": [1, 0] * 10})
    out = segment_lift(df, "seg").set_index("segment")
    assert np.isnan(out.loc["X", "lift"])
    assert out.loc["Y", "n_t"] == 5
