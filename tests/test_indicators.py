"""Tests: n-day indicators (n = 20 by default), sorting by volatility, Excel outputs."""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.statistics import DEFAULT_N_DAYS, compute_n_day_indicators, validate_n_days

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data/processed/returns_daily.csv"


@pytest.fixture
def rets():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2021-01-01", periods=250)
    return pd.DataFrame(rng.normal(0.0005, [0.01, 0.02, 0.015, 0.005], (250, 4)), index=idx, columns=list("ABCD"))


def test_default_is_20(rets):
    assert DEFAULT_N_DAYS == 20
    assert compute_n_day_indicators(rets).n_days == 20


def test_scaling_matches_numpy(rets):
    x, n = rets.to_numpy(), 7
    ind = compute_n_day_indicators(rets, n)
    np.testing.assert_allclose(ind.expected_return, x.mean(0) * n, atol=1e-15)
    np.testing.assert_allclose(ind.volatility, x.std(0, ddof=1) * np.sqrt(n), atol=1e-15)
    np.testing.assert_allclose(ind.covariance, np.cov(x.T) * n, atol=1e-15)


def test_sorted_by_decreasing_volatility_same_for_every_n(rets):
    a, b = compute_n_day_indicators(rets, 5), compute_n_day_indicators(rets, 60)
    assert a.sorted_assets == b.sorted_assets
    assert (np.diff(a.sorted_volatility.to_numpy()) <= 0).all()
    assert list(a.sorted_volatility.index) == a.sorted_assets
    assert set(a.sorted_assets) == set(rets.columns)


@pytest.mark.parametrize("bad", [0, -3, 1261, 2.5, "abc", None, True, float("nan")])
def test_invalid_n_raises(bad):
    with pytest.raises(ValueError):
        validate_n_days(bad)


@pytest.mark.parametrize("good", [1, 20, 252, 1260, 20.0])
def test_valid_n(good):
    assert validate_n_days(good) == int(good)


@pytest.mark.skipif(not REAL.exists(), reason="run scripts/export_returns.py first")
def test_real_data_112_assets_with_synthetic_flagged():
    r = pd.read_csv(REAL, index_col=0, parse_dates=True)
    uni = pd.read_csv(ROOT / "data/processed/universe.csv").set_index("ticker")
    assert r.shape == (5417, 112) and "SPY" not in r.columns
    assert set(r.columns) <= set(uni.index)
    assert sorted(uni.index[uni["data_source"] == "SYNTHETIC"]) == ["SYN1", "SYN2"]
    ind = compute_n_day_indicators(r)
    assert ind.covariance.shape == (112, 112) and len(ind.sorted_assets) == 112
    assert ind.sorted_assets[0] == "AMD" and ind.sorted_assets[-1] == "JNJ"


@pytest.mark.skipif(not (ROOT / "results/excel/2_indicateurs_n_jours.xlsx").exists(), reason="Excel files not generated")
def test_excel_files_pass_checker():
    out = subprocess.run([sys.executable, str(ROOT / "scripts/check_outputs.py")], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert out.returncode == 0, out.stdout + out.stderr
