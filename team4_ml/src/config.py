from __future__ import annotations
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA_PATH=ROOT/"data"/"portfolio_dataset.xlsx"
OUTPUT_DIR=ROOT/"outputs"
MODEL_PATH=ROOT/"models"/"selected_model.joblib"
TARGET="target_20d"
HORIZON_TRADING_DAYS=20
RANDOM_STATE=42
N_ESTIMATORS=200
MIN_SAMPLES_LEAF=20
RIDGE_ALPHA=1.0
N_JOBS=-1
RAW_NUMERIC_FEATURES=["return_1d","return_5d","return_20d","volatility_20d","ma_5","ma_20","momentum_20d"]
NUMERIC_FEATURES=["return_1d","return_5d","return_20d","volatility_20d","ma_5_to_ma_20","momentum_20d_over_ma_20"]
CATEGORICAL_FEATURES=["sector"]
