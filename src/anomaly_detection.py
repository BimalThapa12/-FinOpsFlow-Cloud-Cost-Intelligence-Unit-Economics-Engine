"""Past-only rolling baseline and financial contributor analysis."""
import numpy as np
import pandas as pd
from src.config import ANOMALY_DIR, WINDOW_SIZE, Z_THRESHOLD, MIN_EXCESS_COST
from src.analytics_common import export_reports


def score_costs(frame):
    frame = frame.copy().sort_values("BillingDate")
    historical = frame["DailyCost"].shift(1).rolling(WINDOW_SIZE, min_periods=WINDOW_SIZE)
    frame["RollingMean"] = historical.mean()
    frame["RollingStd"] = historical.std()
    frame["ExcessCost"] = frame["DailyCost"] - frame["RollingMean"]
    std = frame["RollingStd"]
    frame["ZScore"] = frame["ExcessCost"] / std.replace(0, np.nan)
    flat_spike = std.eq(0) & frame["ExcessCost"].gt(0)
    frame["IsAnomaly"] = (frame["ZScore"].ge(Z_THRESHOLD) | flat_spike) & frame["ExcessCost"].ge(MIN_EXCESS_COST)
    frame["Severity"] = np.select(
        [frame["DailyCost"].isna() | frame["RollingMean"].isna(),
         frame["IsAnomaly"] & (frame["ZScore"].ge(3) | flat_spike),
         frame["IsAnomaly"], frame["ZScore"].ge(1.5)],
        ["Insufficient Data", "Critical", "High", "Warning"], default="Normal")
    return frame


def detect_anomalies(analytics, output_dir=None):
    op = analytics["operational_cost"].set_index("BillingDate").sort_index()
    dates = pd.date_range(op.index.min(), op.index.max(), freq="D")
    daily = op["UsageBilledCost"].reindex(dates).rename("DailyCost").rename_axis("BillingDate").reset_index()
    daily = score_costs(daily)
    anomalies = daily[daily["IsAnomaly"]].copy()
    service_data = analytics["daily_service_usage"]
    parts = []
    # Missing service on a present billing day is assumed zero.
    # Missing billing days remain NaN instead of inventing zero cost.
    for service, group in service_data.groupby("ServiceName"):
        values = group.set_index("BillingDate")["BilledCost"].reindex(dates, fill_value=0)
        values.loc[~values.index.isin(op.index)] = np.nan
        frame = values.rename("DailyCost").rename_axis("BillingDate").reset_index()
        frame["ServiceName"] = service
        parts.append(score_costs(frame))
    service_daily = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=[*daily.columns, "ServiceName"])
    service_anomalies = service_daily[service_daily["IsAnomaly"].astype(bool)].copy()
    service_anomalies = service_anomalies.sort_values("ExcessCost", ascending=False)
    root = service_daily[
        service_daily["BillingDate"].isin(anomalies["BillingDate"]) & service_daily["ExcessCost"].gt(0)
    ].copy()
    root["ContributionPercentage"] = root["ExcessCost"] / root.groupby("BillingDate")["ExcessCost"].transform("sum") * 100
    root = root.sort_values(["BillingDate", "ExcessCost"], ascending=[True, False])
    return export_reports({
        "daily_cost_analysis": daily, "daily_anomalies": anomalies,
        "service_daily_analysis": service_daily, "service_anomalies": service_anomalies,
        "root_cause_analysis": root
    }, ANOMALY_DIR if output_dir is None else output_dir)
