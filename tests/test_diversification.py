"""Tests of the interpretation helpers. Run from the repo root:  python -m pytest -v"""
import numpy as np
import pandas as pd
import pytest

from src.statistics import (compute_statistical_estimates, pair_portfolio_risk,
                            sector_correlation, top_correlated_pairs)


@pytest.fixture
def corr3() -> pd.DataFrame:
    m = np.array([[1, .9, .1], [.9, 1, -.2], [.1, -.2, 1]])
    return pd.DataFrame(m, index=list("ABC"), columns=list("ABC"))


def test_top_pairs(corr3):
    hi = top_correlated_pairs(corr3, 1, largest=True).iloc[0]
    assert (hi.asset_1, hi.asset_2, hi.correlation) == ("A", "B", 0.9)
    lo = top_correlated_pairs(corr3, 1, largest=False).iloc[0]
    assert (lo.asset_1, lo.asset_2, lo.correlation) == ("B", "C", -0.2)
    allp = top_correlated_pairs(corr3, 10)                      # n larger than #pairs
    assert len(allp) == 3 and allp.correlation.is_monotonic_decreasing


def test_top_pairs_errors(corr3):
    with pytest.raises(ValueError):
        top_correlated_pairs(corr3, 0)
    with pytest.raises(ValueError):
        top_correlated_pairs(corr3.iloc[:2, :], 1)              # not square


def test_sector_correlation_hand_values():
    c = np.array([[1, .8, .2, .4], [.8, 1, .0, .2], [.2, .0, 1, .6], [.4, .2, .6, 1]])
    corr = pd.DataFrame(c, index=list("ABCD"), columns=list("ABCD"))
    sec = pd.Series({"A": "X", "B": "X", "C": "Y", "D": "Y"})
    out = sector_correlation(corr, sec)
    assert out.loc["X", "X"] == pytest.approx(.8) and out.loc["Y", "Y"] == pytest.approx(.6)
    assert out.loc["X", "Y"] == pytest.approx((.2 + .4 + .0 + .2) / 4)
    assert out.loc["X", "Y"] == out.loc["Y", "X"]


def test_sector_correlation_single_asset_and_missing():
    corr = pd.DataFrame(np.eye(2), index=["A", "B"], columns=["A", "B"])
    out = sector_correlation(corr, pd.Series({"A": "X", "B": "Y"}))
    assert np.isnan(out.loc["X", "X"]) and out.loc["X", "Y"] == 0.0
    with pytest.raises(ValueError, match="no sector"):
        sector_correlation(corr, pd.Series({"A": "X"}))


def _cov(rho, s=0.1):
    return pd.DataFrame([[s * s, rho * s * s], [rho * s * s, s * s]], index=["A", "B"], columns=["A", "B"])


def test_pair_risk_extremes_and_zero_correlation():
    r1 = pair_portfolio_risk(_cov(1.0), "A", "B")
    assert r1["vol_portfolio"] == pytest.approx(0.1) and r1["diversification_gain"] == pytest.approx(0.0)
    r2 = pair_portfolio_risk(_cov(-1.0), "A", "B")
    assert r2["vol_portfolio"] == pytest.approx(0.0, abs=1e-12) and r2["diversification_gain"] == pytest.approx(1.0)
    r0 = pair_portfolio_risk(_cov(0.0), "A", "B")
    assert r0["vol_portfolio"] == pytest.approx(np.sqrt(0.5) * 0.1)
    assert r0["diversification_gain"] == pytest.approx(1 - np.sqrt(0.5))
    assert r0["correlation"] == pytest.approx(0.0)


def test_pair_risk_errors():
    c = _cov(0.3)
    with pytest.raises(ValueError, match="different"):
        pair_portfolio_risk(c, "A", "A")
    for w in (0, 1, -0.1, 1.5):
        with pytest.raises(ValueError, match="weight_a"):
            pair_portfolio_risk(c, "A", "B", w)
    with pytest.raises(KeyError):
        pair_portfolio_risk(c, "A", "Z")
    with pytest.raises(ValueError, match="zero-variance"):
        pair_portfolio_risk(pd.DataFrame(np.zeros((2, 2)), index=["A", "B"], columns=["A", "B"]), "A", "B")


def test_consistency_with_estimates():
    rng = np.random.default_rng(3)
    X = rng.normal(size=(300, 5)) @ (rng.normal(size=(5, 5)) * 0.01)
    r = pd.DataFrame(X, index=pd.bdate_range("2020-01-01", periods=300), columns=list("ABCDE"))
    e = compute_statistical_estimates(r, 20)
    res = pair_portfolio_risk(e.covariance, "A", "C", 0.3)
    assert res["correlation"] == pytest.approx(e.correlation.loc["A", "C"])
    w = pd.Series({"A": 0.3, "C": 0.7})
    sub = e.covariance.loc[["A", "C"], ["A", "C"]].to_numpy()
    assert res["vol_portfolio"] == pytest.approx(np.sqrt(w.to_numpy() @ sub @ w.to_numpy()))
