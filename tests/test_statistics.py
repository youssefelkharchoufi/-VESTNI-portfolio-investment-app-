"""Tests of the statistics module. Run from the repo root:  python -m pytest -v"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.statistics import (
    assert_positive_semidefinite, calculate_correlation, calculate_covariance,
    calculate_mean_returns, calculate_volatility, compute_statistical_estimates,
)

REAL = Path(__file__).resolve().parents[1] / "data" / "processed" / "returns_daily.csv"


# ----------------------------------------------------------------- fixtures
@pytest.fixture
def toy() -> pd.DataFrame:
    """4 observations, 2 assets, hand-computed expected values below."""
    idx = pd.bdate_range("2024-01-01", periods=4)
    return pd.DataFrame({"A": [0.01, 0.03, -0.01, 0.01],
                         "B": [0.02, -0.01, 0.00, 0.01]}, index=idx)


@pytest.fixture
def synth() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    n, p = 500, 8
    L = rng.normal(size=(p, p)) * 0.01
    X = rng.normal(size=(n, p)) @ L + 0.0004
    return pd.DataFrame(X, index=pd.bdate_range("2020-01-01", periods=n),
                        columns=[f"T{i}" for i in range(p)])


# ------------------------------------------------- hand-computed (toy) values
# A: mean 0.01, deviations (0, .02, -.02, 0)  -> var = 0.0008/3
# B: mean 0.005, deviations (.015,-.015,-.005,.005) -> var = 0.0005/3
# cov(A,B) = (0*.015 + .02*(-.015) + (-.02)*(-.005) + 0)/3 = -0.0002/3
def test_toy_mean_var_cov(toy):
    mu = calculate_mean_returns(toy, horizon_days=1, min_obs=2)
    assert mu["A"] == pytest.approx(0.01) and mu["B"] == pytest.approx(0.005)
    cov = calculate_covariance(toy, horizon_days=1, min_obs=2)
    assert cov.loc["A", "A"] == pytest.approx(0.0008 / 3)
    assert cov.loc["B", "B"] == pytest.approx(0.0005 / 3)
    assert cov.loc["A", "B"] == pytest.approx(-0.0002 / 3)
    assert cov.loc["B", "A"] == cov.loc["A", "B"]
    vol = calculate_volatility(toy, horizon_days=1, min_obs=2)
    assert vol["A"] == pytest.approx(np.sqrt(0.0008 / 3))


def test_toy_correlation(toy):
    c = calculate_correlation(toy, min_obs=2)
    expected = (-0.0002 / 3) / np.sqrt((0.0008 / 3) * (0.0005 / 3))
    assert c.loc["A", "B"] == pytest.approx(expected)
    assert c.loc["A", "A"] == 1.0


# --------------------------------------------------------- mathematical checks
def test_matches_numpy_and_pandas(synth):
    cov = calculate_covariance(synth, horizon_days=1)
    np.testing.assert_allclose(cov.to_numpy(), np.cov(synth.to_numpy().T, ddof=1), rtol=1e-12)
    np.testing.assert_allclose(cov.to_numpy(), synth.cov().to_numpy(), rtol=1e-12)
    np.testing.assert_allclose(calculate_correlation(synth).to_numpy(),
                               synth.corr().to_numpy(), atol=1e-12)


def test_horizon_scaling(synth):
    h = 20
    np.testing.assert_allclose(calculate_covariance(synth, h).to_numpy(),
                               h * calculate_covariance(synth, 1).to_numpy())
    np.testing.assert_allclose(calculate_mean_returns(synth, h).to_numpy(),
                               h * calculate_mean_returns(synth, 1).to_numpy())
    np.testing.assert_allclose(calculate_volatility(synth, h).to_numpy(),
                               np.sqrt(h) * calculate_volatility(synth, 1).to_numpy())


def test_covariance_properties(synth):
    cov = calculate_covariance(synth)
    M = cov.to_numpy()
    assert (M == M.T).all()                                   # exactly symmetric
    assert np.linalg.eigvalsh(M).min() > 0                    # positive definite here
    np.testing.assert_allclose(np.diag(M), calculate_volatility(synth, 20) ** 2)
    assert list(cov.index) == list(cov.columns) == list(synth.columns)


def test_correlation_properties(synth):
    c = calculate_correlation(synth).to_numpy()
    assert (c == c.T).all() and (np.diag(c) == 1.0).all()
    assert c.min() >= -1.0 and c.max() <= 1.0


def test_labels_and_order_identical_across_outputs(synth):
    shuffled = synth[list(synth.columns[::-1])]
    e = compute_statistical_estimates(shuffled)
    for obj in (e.mu_stat, e.volatility, e.covariance, e.correlation):
        assert list(obj.index) == list(shuffled.columns)
    assert list(e.covariance.columns) == list(shuffled.columns)
    assert e.mu_stat.name == "mu_stat"


# ------------------------------------------------------- window / no look-ahead
def test_window_uses_only_the_last_rows_of_the_slice(synth):
    t = 300
    past = synth.iloc[:t]
    a = calculate_covariance(past, window=100)
    b = calculate_covariance(synth.iloc[t - 100:t])
    pd.testing.assert_frame_equal(a, b)


def test_future_rows_do_not_change_past_estimates(synth):
    t = 300
    corrupted = synth.copy()
    corrupted.iloc[t:] = 0.5                                   # absurd future data
    e1 = compute_statistical_estimates(synth.iloc[:t])
    e2 = compute_statistical_estimates(corrupted.iloc[:t])
    pd.testing.assert_series_equal(e1.mu_stat, e2.mu_stat)
    pd.testing.assert_frame_equal(e1.covariance, e2.covariance)
    assert e1.end == synth.index[t - 1] and e1.n_obs == t


def test_estimates_metadata(synth):
    e = compute_statistical_estimates(synth, horizon_days=20, window=120)
    assert (e.n_obs, e.horizon_days, e.method) == (120, 20, "sample")
    assert e.start == synth.index[-120] and e.end == synth.index[-1]


# ------------------------------------------------------------------ Ledoit-Wolf
def test_ledoit_wolf_is_better_conditioned_when_n_equals_p():
    rng = np.random.default_rng(1)
    X = pd.DataFrame(rng.normal(scale=0.01, size=(30, 30)),
                     index=pd.bdate_range("2021-01-01", periods=30),
                     columns=[f"T{i}" for i in range(30)])
    sample = calculate_covariance(X, 20, "sample")
    lw = calculate_covariance(X, 20, "ledoit_wolf")
    assert np.linalg.eigvalsh(sample.to_numpy()).min() < 1e-12 * np.linalg.eigvalsh(sample.to_numpy()).max()
    assert np.linalg.eigvalsh(lw.to_numpy()).min() > 0
    assert 0.0 < lw.attrs["shrinkage"] <= 1.0
    assert (lw.to_numpy() == lw.to_numpy().T).all()


# ------------------------------------------------------------- explicit errors
@pytest.mark.parametrize("bad_h", [0, -1, 2.5, True, "20", None])
def test_invalid_horizon(synth, bad_h):
    with pytest.raises(ValueError, match="horizon_days"):
        calculate_covariance(synth, bad_h)


@pytest.mark.parametrize("bad_w", [1, 0, 501, 3.5, True])
def test_invalid_window(synth, bad_w):
    with pytest.raises(ValueError, match="window"):
        calculate_mean_returns(synth, window=bad_w)


def test_invalid_method(synth):
    with pytest.raises(ValueError, match="method"):
        calculate_covariance(synth, method="magic")


def test_invalid_inputs(synth):
    nan = synth.copy(); nan.iloc[5, 2] = np.nan
    with pytest.raises(ValueError, match="finite"):
        calculate_covariance(nan)
    inf = synth.copy(); inf.iloc[5, 2] = np.inf
    with pytest.raises(ValueError, match="finite"):
        calculate_mean_returns(inf)
    dup_cols = pd.concat([synth, synth[["T0"]]], axis=1)
    with pytest.raises(ValueError, match="duplicated asset"):
        calculate_covariance(dup_cols)
    dup_idx = pd.concat([synth.iloc[:50], synth.iloc[:50]])
    with pytest.raises(ValueError, match="duplicated dates"):
        calculate_covariance(dup_idx)
    with pytest.raises(ValueError, match="sorted"):
        calculate_covariance(synth.iloc[::-1])
    with pytest.raises(ValueError, match="at least"):
        calculate_covariance(synth.iloc[:10])
    with pytest.raises(ValueError, match="> -1"):
        lost = synth.copy(); lost.iloc[3, 0] = -1.0
        calculate_covariance(lost)
    with pytest.raises(ValueError, match="non-numeric"):
        txt = synth.copy(); txt["T0"] = "x"
        calculate_covariance(txt)
    with pytest.raises(ValueError, match="no columns"):
        calculate_covariance(synth.iloc[:, :0])
    with pytest.raises(TypeError):
        calculate_covariance(synth.to_numpy())
    with pytest.raises(TypeError):
        calculate_mean_returns(list(synth["T0"]))


def test_constant_asset(synth):
    const = synth.copy(); const["T0"] = 0.0
    cov = calculate_covariance(const)                         # allowed: variance 0
    assert cov.loc["T0", "T0"] == 0.0
    with pytest.raises(ValueError, match="zero-variance"):
        calculate_correlation(const)


def test_single_asset(synth):
    one = synth[["T0"]]
    assert calculate_covariance(one).shape == (1, 1)
    assert calculate_correlation(one).iloc[0, 0] == 1.0


def test_psd_checker_rejects_indefinite():
    with pytest.raises(ValueError, match="positive semi-definite"):
        assert_positive_semidefinite(np.array([[1.0, 2.0], [2.0, 1.0]]))


# ------------------------------------------------- real dataset (if exported)
@pytest.mark.skipif(not REAL.exists(),
                    reason="run scripts/export_returns.py first to create returns_daily.csv")
def test_real_dataset():
    r = pd.read_csv(REAL, index_col=0, parse_dates=True)
    assert r.shape[1] == 112 and "SPY" not in r.columns   # 110 real + SYN1, SYN2 (synthetic)
    e = compute_statistical_estimates(r, horizon_days=20)
    M = e.covariance.to_numpy()
    assert (M == M.T).all() and np.linalg.eigvalsh(M).min() > 0
    np.testing.assert_allclose(np.diag(M), e.volatility.to_numpy() ** 2)
    assert e.correlation.to_numpy().min() >= -1 and e.correlation.to_numpy().max() <= 1
    assert list(e.mu_stat.index) == list(e.covariance.index) == list(r.columns)
    # rolling 5-year window at a mid-sample decision date: only past data, still PD
    t = r.index[2500]
    w = compute_statistical_estimates(r.loc[:t], window=1260)
    assert w.end == t and w.n_obs == 1260
    assert np.linalg.eigvalsh(w.covariance.to_numpy()).min() > 0
