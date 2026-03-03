import os
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import joblib
from datetime import timedelta

from keras.models import load_model
from statsmodels.tsa.arima.model import ARIMA

from realtime import get_gold_realtime_idr


BASE_DIR = os.path.dirname(__file__)

CSV_PATH = os.path.join(BASE_DIR, "GAU_IDR Historical Data.csv")

BILSTM_PATH = os.path.join(BASE_DIR, "..", "models", "bilstm_residual_model.keras")
SCALER_PATH = os.path.join(BASE_DIR, "..", "models", "scaler_residuals.pkl")

TIMESTEPS = 60


bilstm = load_model(BILSTM_PATH)
scaler_res = joblib.load(SCALER_PATH)


def load_and_clean():
    df = pd.read_csv(CSV_PATH)

    if "Price" in df.columns and "Close" not in df.columns:
        df.rename(columns={"Price": "Close"}, inplace=True)

    df = df[["Date", "Close"]].copy()

    df["Close"] = (
        df["Close"].astype(str)
        .str.replace(",", "", regex=False)
        .str.replace(".", "", regex=False)
    )
    df["Close"] = pd.to_numeric(df["Close"], errors="coerce")

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    df = df.dropna(subset=["Date", "Close"])
    df = df[df["Close"] >= 100000]

    df = df.sort_values("Date").reset_index(drop=True)
    return df


def choose_best_arima(close_series):
    candidates = [
        ("ARIMA(0,1,0)_drift", (0, 1, 0), True),
        ("ARIMA(1,1,0)", (1, 1, 0), False),
        ("ARIMA(0,1,1)", (0, 1, 1), False),
        ("ARIMA(1,1,1)", (1, 1, 1), False),
    ]

    results = []

    for _, order, drift in candidates:
        try:
            if drift:
                model = ARIMA(close_series, order=order, trend="t")
            else:
                model = ARIMA(close_series, order=order)

            fit = model.fit()
            results.append((fit.aic, fit))
        except Exception:
            pass

    if not results:
        raise ValueError("ARIMA candidates failed to fit.")

    best = min(results, key=lambda x: x[0])
    return best[1]


def predict_one_step_for_admin():
    df = load_and_clean()
    close = df["Close"].values
    dates = df["Date"].values

    arima_fit = choose_best_arima(close)

    residuals = arima_fit.resid.reshape(-1, 1)
    scaled = scaler_res.transform(residuals)

    X_list = []
    for i in range(TIMESTEPS, len(scaled)):
        X_list.append(scaled[i - TIMESTEPS:i, 0])

    X = np.array(X_list).reshape(-1, TIMESTEPS, 1)
    y_pred_scaled = bilstm.predict(X, verbose=0)
    y_pred_residual = scaler_res.inverse_transform(y_pred_scaled)[:, 0]

    fitted = arima_fit.fittedvalues
    idx = TIMESTEPS

    hybrid = fitted[idx:] + y_pred_residual
    actual = close[idx:]

    mse = float(np.mean((hybrid - actual) ** 2))
    mae = float(np.mean(np.abs(hybrid - actual)))
    mape = float(np.mean(np.abs((hybrid - actual) / actual)) * 100)

    tail = 20
    hybrid_tail = hybrid[-tail:]
    actual_tail = actual[-tail:]
    dates_tail = dates[idx:][-tail:]

    date_labels = [pd.to_datetime(d).strftime("%d-%m-%Y") for d in dates_tail]

    return (
        date_labels,
        actual_tail.tolist(),
        hybrid_tail.tolist(),
        mse,
        mae,
        mape,
    )


def predict_next_days(n_days: int):
    if n_days < 1:
        raise ValueError("n_days must be >= 1")

    df = load_and_clean()
    close = df["Close"].values.astype(float).tolist()

    
    rt = get_gold_realtime_idr()
    if rt is not None and "gold_idr" in rt:
        close[-1] = float(rt["gold_idr"])  

        
        try:
            last_date = pd.to_datetime(rt.get("timestamp")).date()
        except Exception:
            last_date = df["Date"].iloc[-1].date()
    else:
        
        last_date = df["Date"].iloc[-1].date()

    arima_fit = choose_best_arima(np.array(close))
    residuals = list(arima_fit.resid)

    preds = []

    for _ in range(n_days):
        pred_arima = float(arima_fit.forecast(steps=1)[0])

        last_res = np.array(residuals[-TIMESTEPS:]).reshape(-1, 1)
        scaled_last = scaler_res.transform(last_res)

        X_input = scaled_last.reshape(1, TIMESTEPS, 1)
        pred_res_scaled = bilstm.predict(X_input, verbose=0)
        pred_residual = float(scaler_res.inverse_transform(pred_res_scaled)[0][0])

        hybrid = pred_arima + pred_residual
        preds.append(hybrid)

        residuals.append(pred_residual)

    pred_dates = [
        (last_date + timedelta(days=i + 1)).strftime("%d-%m-%Y")
        for i in range(n_days)
    ]

    return preds, pred_dates


def get_last_date():

    rt = get_gold_realtime_idr()
    if rt is not None and rt.get("timestamp"):
        try:
            return pd.to_datetime(rt["timestamp"]).date()
        except Exception:
            pass

    df = load_and_clean()
    return df["Date"].iloc[-1].date()
