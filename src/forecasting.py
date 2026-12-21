"""Short-horizon demonstration forecast with a held-out comparison."""
import numpy as np
import pandas as pd
from src.config import FORECAST_DIR, FORECAST_DAYS
from src.analytics_common import export_reports


def predict(history, days, name):
    last_week = history.iloc[-7:].to_numpy()
    if name == "Trailing 7-day mean":
        return np.repeat(last_week.mean(), days)
    if name == "Weekly naive":
        return np.resize(last_week, days)
    raise ValueError(f"Unknown method: {name}")


def forecast_costs(analytics, output_dir=None):
    series = (analytics["operational_cost"].set_index("BillingDate")
              ["UsageBilledCost"].sort_index().asfreq("D"))
    horizon = int(FORECAST_DAYS)
    if horizon < 1:
        raise ValueError("FORECAST_DAYS must be positive")
    if len(series) < 14 or series.isna().any():
        raise ValueError("Forecast requires at least 14 consecutive days of billing data")
    train, test = series.iloc[:-7], series.iloc[-7:]
    models = ["Trailing 7-day mean", "Weekly naive"]
    rows = []
    for name in models:
        error = test.to_numpy() - predict(train, len(test), name)
        rows.append({"Model": name, "MAE": np.abs(error).mean(), "RMSE": np.sqrt((error**2).mean()),
                     "HoldoutDays": len(test), "TrainingDays": len(train)})
    metrics = pd.DataFrame(rows).sort_values("MAE").reset_index(drop=True)
    selected = metrics.iloc[0]["Model"]
    metrics["Selected"] = metrics["Model"].eq(selected)
    future = pd.DataFrame({
        "BillingDate": pd.date_range(series.index.max() + pd.Timedelta(days=1), periods=horizon, freq="D"),
        "ForecastUsageBilledCost": predict(series, horizon, selected),
        "Model": selected, "Currency": "USD", "ForecastOrigin": series.index.max()
    })
    return export_reports({"cost_forecast": future, "forecast_metrics": metrics}, FORECAST_DIR if output_dir is None else output_dir)
