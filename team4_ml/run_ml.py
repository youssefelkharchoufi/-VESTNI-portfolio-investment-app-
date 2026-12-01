"""Compare Group 4 regressors and export a selected model for Team 5."""
from __future__ import annotations
import json,sys
from pathlib import Path
import joblib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"src"))
from config import DATA_PATH,MODEL_PATH,OUTPUT_DIR
from ml_pipeline import compare_and_evaluate,fit_final_and_predict,load_feature_data

def main():
    OUTPUT_DIR.mkdir(parents=True,exist_ok=True); MODEL_PATH.parent.mkdir(parents=True,exist_ok=True)
    print(f"Loading prepared features from {DATA_PATH}",flush=True)
    frame=load_feature_data(DATA_PATH)
    report,val_preds,test_preds,selected=compare_and_evaluate(frame)
    model,predictions=fit_final_and_predict(frame,selected)
    (OUTPUT_DIR/"model_comparison.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    val_preds.to_csv(OUTPUT_DIR/"validation_predictions.csv",index=False)
    test_preds.to_csv(OUTPUT_DIR/"holdout_predictions.csv",index=False)
    predictions.to_csv(OUTPUT_DIR/"predicted_returns.csv",index=False)
    joblib.dump(model,MODEL_PATH)
    print(f"Feature rows: {len(frame):,}; tickers: {frame.ticker.nunique()}")
    print(f"Selected on validation: {selected}")
    scores=report["validation_metrics"]
    print(f"Validation RMSE: RF={scores['random_forest']['rmse']:.6f}; Ridge={scores['ridge']['rmse']:.6f}; baseline={scores['historical_mean_baseline']['rmse']:.6f}")
    print(f"Selected model beat baseline on validation: {report['selected_model_beats_baseline_on_validation_rmse']}")
    scores=report["untouched_test_metrics"]
    print(f"Untouched test RMSE: selected={scores['selected_model']['rmse']:.6f}; baseline={scores['historical_mean_baseline']['rmse']:.6f}")
    print(f"Predictions saved: {OUTPUT_DIR/'predicted_returns.csv'}")
    print("Predictions are 20-trading-day decimal returns; align covariance to the same horizon.")

if __name__=="__main__": main()
