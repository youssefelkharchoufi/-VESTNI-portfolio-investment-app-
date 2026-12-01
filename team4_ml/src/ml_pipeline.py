from __future__ import annotations
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from config import CATEGORICAL_FEATURES,HORIZON_TRADING_DAYS,MIN_SAMPLES_LEAF,N_ESTIMATORS,N_JOBS,NUMERIC_FEATURES,RANDOM_STATE,RAW_NUMERIC_FEATURES,RIDGE_ALPHA,TARGET

REQUIRED_COLUMNS={"date","ticker","sector",TARGET,*RAW_NUMERIC_FEATURES}

def load_feature_data(path: str|Path,sheet_name: str="Features_ML")->pd.DataFrame:
    path=Path(path)
    if not path.exists(): raise FileNotFoundError(f"Dataset not found: {path}")
    frame=pd.read_excel(path,sheet_name=sheet_name,engine="openpyxl")
    missing=sorted(REQUIRED_COLUMNS.difference(frame.columns))
    if missing: raise ValueError(f"Sheet {sheet_name!r} is missing required columns: {missing}")
    frame=frame.copy(); frame["date"]=pd.to_datetime(frame["date"],errors="coerce")
    frame["ticker"]=frame["ticker"].astype("string").str.strip().str.upper()
    frame["sector"]=frame["sector"].astype("string").fillna("Unknown")
    for col in RAW_NUMERIC_FEATURES+[TARGET]: frame[col]=pd.to_numeric(frame[col],errors="coerce")
    frame=frame.dropna(subset=["date","ticker"]).sort_values(["date","ticker"],kind="stable").reset_index(drop=True)
    den=frame["ma_20"].replace(0,np.nan)
    frame["ma_5_to_ma_20"]=frame["ma_5"]/den
    frame["momentum_20d_over_ma_20"]=frame["momentum_20d"]/den
    return frame

def _make_model(name:str)->Pipeline:
    numeric=Pipeline([("impute",SimpleImputer(strategy="median")),("scale",StandardScaler())])
    categorical=Pipeline([("impute",SimpleImputer(strategy="most_frequent")),("encode",OneHotEncoder(handle_unknown="ignore",sparse_output=True))])
    prep=ColumnTransformer([("numeric",numeric,NUMERIC_FEATURES),("categorical",categorical,CATEGORICAL_FEATURES)])
    if name=="random_forest": reg=RandomForestRegressor(n_estimators=N_ESTIMATORS,min_samples_leaf=MIN_SAMPLES_LEAF,max_features=0.8,random_state=RANDOM_STATE,n_jobs=N_JOBS)
    elif name=="ridge": reg=Ridge(alpha=RIDGE_ALPHA,solver="lsqr")
    else: raise ValueError(f"Unknown model: {name}")
    return Pipeline([("features",prep),("regressor",reg)])

def _metrics(actual:pd.Series,predicted:np.ndarray)->dict[str,float|int]:
    y=actual.to_numpy(dtype=float); p=np.asarray(predicted,dtype=float); err=p-y
    ss_total=float(np.square(y-y.mean()).sum()); ss_res=float(np.square(err).sum())
    return {"n":int(len(y)),"mae":float(np.mean(np.abs(err))),"rmse":float(np.sqrt(np.mean(np.square(err)))),"r2":float(1-ss_res/ss_total) if ss_total>0 else float("nan"),"actual_mean":float(y.mean()),"predicted_mean":float(p.mean())}

def _date_splits(frame:pd.DataFrame):
    labeled=frame.dropna(subset=[TARGET]).copy(); dates=pd.Index(sorted(labeled["date"].unique()))
    gap=HORIZON_TRADING_DAYS
    if len(dates)<gap*5: raise ValueError("Not enough unique dates for chronological validation and test.")
    val_idx=int(len(dates)*0.60); test_idx=int(len(dates)*0.80)
    val_idx=max(val_idx,gap+1); test_idx=max(test_idx,val_idx+gap+1)
    if test_idx>=len(dates): raise ValueError("Could not create non-empty chronological splits.")
    val_start=pd.Timestamp(dates[val_idx]); test_start=pd.Timestamp(dates[test_idx])
    val_train_end=pd.Timestamp(dates[val_idx-gap]); pretest_end=pd.Timestamp(dates[test_idx-gap])
    train=labeled[labeled.date<=val_train_end]
    val=labeled[(labeled.date>=val_start)&(labeled.date<=pretest_end)]
    pretest=labeled[labeled.date<=pretest_end]; test=labeled[labeled.date>=test_start]
    if any(x.empty for x in (train,val,pretest,test)): raise ValueError("A chronological data partition is empty.")
    return train,val,pretest,test,val_start,test_start

def compare_and_evaluate(frame:pd.DataFrame):
    train,val,pretest,test,val_start,test_start=_date_splits(frame); cols=NUMERIC_FEATURES+CATEGORICAL_FEATURES
    vp=val[["date","ticker","sector",TARGET]].copy(); scores={}
    for name in ("random_forest","ridge"):
        model=_make_model(name); model.fit(train[cols],train[TARGET]); p=model.predict(val[cols])
        vp[f"{name}_prediction"]=p; scores[name]=_metrics(val[TARGET],p)
    vp["historical_mean_baseline"]=vp.ticker.map(train.groupby("ticker")[TARGET].mean())
    scores["historical_mean_baseline"]=_metrics(val[TARGET],vp.historical_mean_baseline.to_numpy())
    selected=min(("random_forest","ridge"),key=lambda n:(scores[n]["rmse"],scores[n]["mae"]))
    test_model=_make_model(selected); test_model.fit(pretest[cols],pretest[TARGET])
    tp=test[["date","ticker","sector",TARGET]].copy()
    tp["selected_model_prediction"]=test_model.predict(test[cols])
    tp["historical_mean_baseline"]=tp.ticker.map(pretest.groupby("ticker")[TARGET].mean())
    test_scores={"selected_model":_metrics(test[TARGET],tp.selected_model_prediction.to_numpy()),"historical_mean_baseline":_metrics(test[TARGET],tp.historical_mean_baseline.to_numpy())}
    report={"selection_rule":"Choose lower validation RMSE between Random Forest and Ridge; break ties by MAE.","selected_model":selected,"validation_start":val_start.date().isoformat(),"test_start":test_start.date().isoformat(),"target":TARGET,"target_horizon_trading_days":HORIZON_TRADING_DAYS,"validation_train_rows":len(train),"validation_rows":len(val),"test_train_rows":len(pretest),"test_rows":len(test),"embargo_trading_days":HORIZON_TRADING_DAYS,"validation_metrics":scores,"selected_model_beats_baseline_on_validation_rmse":bool(scores[selected]["rmse"]<scores["historical_mean_baseline"]["rmse"]),"untouched_test_metrics":test_scores,"interpretation":"Model selection uses validation only; final test metrics are not used to select a model. Forecast metrics do not prove portfolio improvement."}
    return report,vp,tp,selected

def fit_final_and_predict(frame:pd.DataFrame,model_name:str):
    labeled=frame.dropna(subset=[TARGET]); latest=frame.sort_values(["date","ticker"],kind="stable").groupby("ticker",sort=True,as_index=False).tail(1).copy()
    if labeled.empty or latest.empty: raise ValueError("No labeled training rows or latest feature rows are available.")
    cols=NUMERIC_FEATURES+CATEGORICAL_FEATURES; model=_make_model(model_name); model.fit(labeled[cols],labeled[TARGET])
    latest["expected_return_20d"]=model.predict(latest[cols])
    pred=latest[["ticker","date","expected_return_20d"]].rename(columns={"date":"prediction_date"})
    pred["horizon_trading_days"]=HORIZON_TRADING_DAYS; pred["return_unit"]="decimal simple return"
    return model,pred.sort_values("ticker").reset_index(drop=True)
