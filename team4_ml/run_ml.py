"""Manual runner for Group 4's horizon-aware ML pipeline."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from src.config import DATA_PATH, MODEL_DIR, OUTPUT_DIR
from src.ml_pipeline import run_ml_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Train/evaluate ML for a client-selected calendar horizon.")
    parser.add_argument("--horizon-value", type=int, required=True, help="Positive whole number selected by the client.")
    parser.add_argument("--horizon-unit", choices=["days", "weeks", "months", "years"], required=True)
    args = parser.parse_args()

    result = run_ml_pipeline(DATA_PATH, args.horizon_value, args.horizon_unit, include_model=True)
    horizon = result["horizon"]
    label = re.sub(r"[^a-zA-Z0-9]+", "", horizon["label"])
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / f"model_comparison_{label}.json").write_text(
        json.dumps(result["report"], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    result["validation_predictions"].to_csv(OUTPUT_DIR / f"validation_predictions_{label}.csv", index=False)
    result["test_predictions"].to_csv(OUTPUT_DIR / f"holdout_predictions_{label}.csv", index=False)
    result["predictions"].to_csv(OUTPUT_DIR / f"predicted_returns_{label}.csv", index=False)
    # Compact, ranked 112-row handoff and aligned paired vectors.
    result["ranking"].to_csv(OUTPUT_DIR / f"expected_returns_ranking_{label}.csv", index=False)
    vector_payload = {
        "horizon": horizon,
        "sort_order": "expected_return descending; ticker ascending for ties",
        "tickers_vector": result["tickers_vector"],
        "expected_returns_vector": result["expected_returns_vector"].tolist(),
        "return_unit": "decimal simple return",
    }
    vector_json = json.dumps(vector_payload, indent=2, ensure_ascii=False)
    (OUTPUT_DIR / f"expected_return_vectors_{label}.json").write_text(vector_json, encoding="utf-8")
    # Keep stable latest filenames as well as horizon-specific copies.
    result["predictions"].to_csv(OUTPUT_DIR / "predicted_returns.csv", index=False)
    result["ranking"].to_csv(OUTPUT_DIR / "expected_returns_ranking.csv", index=False)
    (OUTPUT_DIR / "expected_return_vectors.json").write_text(vector_json, encoding="utf-8")
    joblib.dump(result["model"], MODEL_DIR / f"selected_model_{label}.joblib")

    print(f"Horizon: {horizon['value']} {horizon['unit']}(s), calendar-based")
    print(f"Assets: {len(result['tickers_vector'])}")
    print(f"Selected model on validation: {result['selected_model']}")
    for name, metrics in result["report"]["validation_metrics"].items():
        print(f"Validation {name} RMSE: {metrics['rmse']:.6f}")
    for name, metrics in result["report"]["untouched_test_metrics"].items():
        print(f"Test {name} RMSE: {metrics['rmse']:.6f}")
    print(f"Ranked CSV: {OUTPUT_DIR / ('expected_returns_ranking_' + label + '.csv')}")
    print(f"Paired vectors: {OUTPUT_DIR / ('expected_return_vectors_' + label + '.json')}")
    print("For optimization, reorder expected returns to match the covariance ticker order.")


if __name__ == "__main__":
    main()
