"""VESTNI frontend & integration tests.

Pure tests run everywhere. Integration tests call the REAL Team 3, Team 4,
Team 5 (CPLEX), and comparaison.py modules through app.py's frontend layer.
"""
import sys
import types
from pathlib import Path

import numpy as np
import pytest

FRONTEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
for p in (FRONTEND_ROOT, REPO_ROOT):
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))

from frontend import charts, config as C, formatting as F, theme  # noqa: E402
from frontend.navigation import NAV_ITEMS, build_pages  # noqa: E402
from frontend.tables import allocation_rows, overlap  # noqa: E402


# ---------------------------------------------------------------- pure tests
def test_risk_mapping_is_exact_and_monotonic():
    lam = {k: v["lambda"] for k, v in C.RISK_PROFILES.items()}
    assert lam == {"Low": 20.0, "Medium": 5.0, "High": 1.0}
    assert lam["Low"] > lam["Medium"] > lam["High"] > 0


def test_official_logo_asset_present():
    assert theme.LOGO_PATH.is_file()
    svg = theme.LOGO_PATH.read_text(encoding="utf-8")
    assert "<svg" in svg and "#0D1B2A" in svg and "#D4AF37" in svg
    assert theme.logo_data_uri().startswith("data:image/svg+xml;base64,")


def test_navigation_gating():
    assert [k for k, _, _ in NAV_ITEMS] == ["home", "stat", "ml", "compare"]
    locked = build_pages(unlocked=False)
    assert list(locked.keys()) == ["home"]
    unlocked = build_pages(unlocked=True)
    assert list(unlocked.keys()) == ["home", "stat", "ml", "compare"]
    partial_a = build_pages(allowed={"home", "stat"})
    assert list(partial_a.keys()) == ["home", "stat"]
    partial_b = build_pages(allowed={"home", "ml"})
    assert list(partial_b.keys()) == ["home", "ml"]


@pytest.mark.parametrize(
    "value,ok",
    [
        (1000, True),
        (0.01, True),
        (0, False),
        (-5, False),
        (None, False),
        (float("nan"), False),
        (float("inf"), False),
        ("abc", False),
    ],
)
def test_capital_validation(value, ok):
    assert (F.validate_capital(value) is None) is ok


def test_configuration_validation():
    assert F.validate_configuration(20, "Medium", 1000, [10, 20]) == []
    assert F.validate_configuration(25, "Medium", 1000, [10, 20])
    assert F.validate_configuration(20, "Extreme", 1000, [10, 20])
    assert F.validate_configuration(True, "Low", 1000, [1, 10])


def test_capital_allocation_sums_to_capital():
    amounts = F.allocate_capital([0.5, 0.3, 0.2], 200_000)
    assert amounts == pytest.approx([100_000, 60_000, 40_000])
    assert sum(amounts) == pytest.approx(200_000)


def test_formatting_handles_missing():
    assert F.pct(None) == F.NA and F.metric_value("sharpe_ratio", float("nan")) == F.NA
    assert F.pct(0.1234) == "12.34%" and F.money(1234.6) == "$1,235"


def test_chart_specs_are_json_serialisable():
    import json

    rows = [{"ticker": "A", "weight": 0.6, "rank": 1}, {"ticker": "B", "weight": 0.4, "rank": 2}]
    for mode in ("dark", "light"):
        for spec in (
            charts.allocation_donut(rows, mode=mode),
            charts.ranked_bars(rows, "#D4AF37", mode=mode),
            charts.weights_comparison([{"ticker": "A", "portfolio": "x", "weight": 0.1}], ["A"], mode=mode),
            charts.two_line_chart([{"date": "2020-01-01", "value": 1, "portfolio": "x"}], "t", ".2f", mode=mode),
        ):
            json.dumps(spec)


def test_theme_palettes_cover_dark_and_light():
    assert set(C.THEMES) == {"dark", "light"}
    for mode in ("dark", "light"):
        p = C.palette(mode)
        for key in ("bg", "surface", "surface_alt", "sidebar_bg", "text", "text_2", "gold", "color_a", "color_b"):
            assert p[key]
        assert p["color_a"] != p["color_b"]


# ------------------------------------------------------- integration tests
def _install_docplex_stub():
    try:
        import docplex.mp.model  # noqa: F401
        return False
    except ImportError:
        for name in ("docplex", "docplex.mp", "docplex.mp.model"):
            sys.modules[name] = types.ModuleType(name)
        sys.modules["docplex.mp.model"].Model = object
        return True


STUBBED = _install_docplex_stub()
pytestmark_integration = pytest.mark.skipif(
    not (REPO_ROOT / "data/processed/returns_daily.csv").exists(), reason="data missing"
)


@pytest.fixture(scope="module")
def backend(tmp_path_factory):
    import app
    import solver

    out = tmp_path_factory.mktemp("ml_output")
    app.ML_OUTPUT_DIR = out
    app.ML_METADATA_PATH = out / "model_metadata.json"
    calls = {"build": [], "predict": [], "fail_b": False}

    if STUBBED:
        from scipy.optimize import minimize

        def build(expected_returns, covariance_matrix, risk_aversion, asset_ids, covariance_asset_ids):
            calls["build"].append(
                {
                    "mu": np.array(expected_returns),
                    "S": np.array(covariance_matrix),
                    "lam": risk_aversion,
                }
            )
            if calls["fail_b"] and len(calls["build"]) % 2 == 0:
                raise ValueError("test: model rejected")
            return types.SimpleNamespace(end=lambda: None), [], [], float(risk_aversion)

        def solve(
            model,
            weights,
            selected,
            *,
            expected_returns,
            covariance_matrix,
            risk_aversion,
            portfolio_name,
            methodology,
            asset_ids,
        ):
            mu, S, lam, n = (
                np.asarray(expected_returns),
                np.asarray(covariance_matrix),
                risk_aversion,
                len(expected_returns),
            )
            r = minimize(
                lambda w: -(w @ mu - lam * w @ S @ w),
                np.ones(n) / n,
                jac=lambda w: -(mu - 2 * lam * S @ w),
                bounds=[(0, 0.3)] * n,
                constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
                method="SLSQP",
            )
            top = np.argsort(-r.x)[:10]
            w = np.zeros(n)
            w[top] = np.clip(r.x[top], 0.01, None)
            w /= w.sum()
            idx = sorted(top.tolist())
            ret, var = float(w @ mu), float(w @ S @ w)
            return solver.PortfolioResult(
                portfolio_name=portfolio_name,
                methodology=methodology,
                status=solver.SolveStatus.OPTIMAL,
                risk_aversion=lam,
                asset_ids=list(asset_ids),
                weights=w.tolist(),
                selected=[int(i in idx) for i in range(n)],
                selected_indices=idx,
                selected_asset_ids=[asset_ids[i] for i in idx],
                selected_weights=[float(w[i]) for i in idx],
                n_selected=len(idx),
                expected_return=ret,
                variance=var,
                volatility=var**0.5,
                objective_value=ret - lam * var,
                objective_recomputed=ret - lam * var,
                feasible_solution_exists=True,
                optimality_proven=True,
                solve_time_seconds=0.0,
                validation={"passed": True, "checks": {"test_double": True}},
                usable=True,
                covariance_sha256=__import__("hashlib").sha256(S.tobytes()).hexdigest(),
            )

        app.build_portfolio_model = build
        app.solve_portfolio_model = solve
    else:
        real_build = app.build_portfolio_model

        def spy(*a, **k):
            calls["build"].append(
                {
                    "mu": np.array(k["expected_returns"]),
                    "S": np.array(k["covariance_matrix"]),
                    "lam": k["risk_aversion"],
                }
            )
            return real_build(*a, **k)

        app.build_portfolio_model = spy

    real_predict = app.predict_expected_returns

    def spy_predict(**k):
        calls["predict"].append(k["horizon_days"])
        return real_predict(**k)

    app.predict_expected_returns = spy_predict
    return app, calls


@pytestmark_integration
def test_horizon_and_lambda_reach_backend_and_are_restored(backend):
    app, calls = backend
    before = (app.HORIZON_DAYS, app.RISK_AVERSION)
    res = app.run_frontend_pipeline(40, 5.0)
    assert (app.HORIZON_DAYS, app.RISK_AVERSION) == before
    assert calls["predict"][-1] == 40
    assert res["statistics"]["horizon_days"] == 40
    assert res["ml"]["metadata"]["prediction_horizon_trading_days"] == 40
    assert [c["lam"] for c in calls["build"][-2:]] == [5.0, 5.0]
    assert res["portfolio_a"].risk_aversion == res["portfolio_b"].risk_aversion == 5.0
    assert res["status"] == "COMPLETE"


@pytestmark_integration
def test_both_portfolios_share_identical_sigma_and_differ_only_in_mu(backend):
    app, calls = backend
    app.run_frontend_pipeline(20, 1.0)
    a, b = calls["build"][-2:]
    assert np.array_equal(a["S"], b["S"])
    assert not np.array_equal(a["mu"], b["mu"])
    assert len(a["mu"]) == 112


@pytestmark_integration
def test_comparison_uses_comparaison_module(backend):
    app, _ = backend
    res = app.run_frontend_pipeline(20, 5.0)
    comp = app.run_frontend_comparison(res, evaluation_days=252)
    import comparaison

    assert isinstance(comp, comparaison.PerformanceComparison)
    d = comp.to_dict()
    assert set(d["portfolio_a"]["metrics"]) == set(comparaison.METRIC_NAMES)
    assert d["metadata"]["observation_count"] == 252
    assert d["metadata"]["out_of_sample_verified"] is False


@pytestmark_integration
def test_invalid_parameters_rejected(backend):
    app, _ = backend
    with pytest.raises(ValueError):
        app.run_frontend_pipeline(True, 1.0)
    with pytest.raises(ValueError):
        app.run_frontend_pipeline(20, -1.0)


@pytestmark_integration
def test_unsupported_horizon_is_a_stage_error(backend):
    app, _ = backend
    with pytest.raises(app.FrontendPipelineError) as e:
        app.run_frontend_pipeline(500, 1.0)
    assert e.value.stage == "Team 4 machine learning"
    from frontend import backend as fb

    msg = fb.explain_exception(e.value)
    assert msg.title == "Unsupported investment horizon"
    assert str(REPO_ROOT) not in msg.message


@pytest.mark.skipif(not STUBBED, reason="failure injection only for the test double")
def test_one_failed_portfolio_gives_partial_and_blocks_comparison(backend):
    app, calls = backend
    calls["fail_b"] = True
    try:
        res = app.run_frontend_pipeline(20, 5.0)
    finally:
        calls["fail_b"] = False
    assert res["status"] == "PARTIAL"
    assert res["portfolio_b"] is None and res["errors"]["portfolio_b"]
    assert res["portfolio_a"].usable
    with pytest.raises(ValueError):
        app.run_frontend_comparison(res)


@pytestmark_integration
def test_allocation_rows_and_overlap(backend):
    app, _ = backend
    res = app.run_frontend_pipeline(20, 5.0)
    rows = allocation_rows(res["portfolio_a"], 250_000)
    assert sum(r["amount"] for r in rows) == pytest.approx(250_000)
    assert [r["weight"] for r in rows] == sorted((r["weight"] for r in rows), reverse=True)
    ov = overlap(rows, allocation_rows(res["portfolio_b"], 250_000))
    assert set(ov) == {"common", "only_a", "only_b"}
