"""Application-wide unit costs using dated business telemetry."""
import logging
import numpy as np
import pandas as pd
from src.config import TELEMETRY_PATH, UNIT_ECONOMICS_DIR, WINDOW_SIZE, EFFICIENCY_THRESHOLD
from src.analytics_common import safe_divide, export_reports

logger = logging.getLogger(__name__)
ACTIVITY = ["APIRequests", "ActiveCustomers", "Transactions", "DataProcessedGB", "Revenue"]


def read_telemetry(path):
    telemetry = pd.read_csv(path)
    required = {"BillingDate", *ACTIVITY}
    if not required.issubset(telemetry.columns):
        raise ValueError(f"Telemetry missing columns: {sorted(required - set(telemetry.columns))}")
    telemetry = telemetry[["BillingDate", *ACTIVITY]].copy()
    telemetry["BillingDate"] = pd.to_datetime(telemetry["BillingDate"], utc=True, errors="raise").dt.tz_localize(None).dt.normalize()
    if telemetry["BillingDate"].isna().any() or telemetry["BillingDate"].duplicated().any():
        raise ValueError("Telemetry must have one non-null row per UTC date")
    for col in ACTIVITY:
        telemetry[col] = pd.to_numeric(telemetry[col], errors="raise")
        if not np.isfinite(telemetry[col]).all() or telemetry[col].lt(0).any():
            raise ValueError(f"Invalid activity or revenue values in {col}")
    return telemetry


def calculate_unit_economics(analytics, telemetry_path=TELEMETRY_PATH, synthetic=True, output_dir=None):
    telemetry = read_telemetry(telemetry_path)
    unit = analytics["operational_cost"].merge(telemetry, on="BillingDate", how="left", validate="one_to_one")
    if unit[ACTIVITY].isna().any().any():
        days = unit.loc[unit[ACTIVITY].isna().any(axis=1), "BillingDate"]
        raise ValueError(f"Telemetry missing for approved billing dates: {days.dt.strftime('%Y-%m-%d').tolist()}")
    unit = unit.sort_values("BillingDate").reset_index(drop=True)
    unit["TelemetryType"] = "Synthetic (demonstration)" if synthetic else "User-provided (unverified)"
    for suffix, activity in [("Request", "APIRequests"), ("Customer", "ActiveCustomers"),
                             ("Transaction", "Transactions"), ("GB", "DataProcessedGB")]:
        unit["CostPer" + suffix] = safe_divide(unit["NetEffectiveCost"], unit[activity])
        unit["OperationalCostPer" + suffix] = safe_divide(unit["UsageEffectiveCost"], unit[activity])
    unit["CloudCostPercentage"] = safe_divide(unit["NetEffectiveCost"], unit["Revenue"]) * 100
    unit["CloudContributionMargin"] = 100 - unit["CloudCostPercentage"]
    # Reindex to calendar days; a missing day makes the trailing baseline unavailable.
    ratio = unit.set_index("BillingDate")["OperationalCostPerTransaction"]
    baseline = ratio.asfreq("D").shift(1).rolling(WINDOW_SIZE, min_periods=WINDOW_SIZE).mean()
    unit["EfficiencyBaseline"] = unit["BillingDate"].map(baseline)
    unit["EfficiencyScore"] = safe_divide(unit["EfficiencyBaseline"], unit["OperationalCostPerTransaction"].where(unit["OperationalCostPerTransaction"] > 0)) * 100
    unit["EfficiencyStatus"] = np.select(
        [unit["EfficiencyScore"].isna(), unit["EfficiencyScore"].gt(120),
         unit["EfficiencyScore"].ge(100), unit["EfficiencyScore"].ge(EFFICIENCY_THRESHOLD)],
        ["Not Evaluated", "Highly Efficient", "Improved Efficiency", "Reduced Efficiency"],
        default="Requires Investigation")
    service = analytics["daily_service_usage"][["BillingDate", "ServiceName", "EffectiveCost"]].rename(columns={"EffectiveCost":"ServiceCost"})
    service = service.merge(telemetry, on="BillingDate", how="left", validate="many_to_one")
    service["TelemetryType"] = unit["TelemetryType"].iloc[0]
    for suffix, col in [("Request", "APIRequests"), ("Transaction", "Transactions"), ("Customer", "ActiveCustomers")]:
        service["CostPer" + suffix] = safe_divide(service["ServiceCost"], service[col])
    total = unit["UsageEffectiveCost"].sum()
    def ratio_total(col):
        denominator = unit[col].sum()
        return total / denominator if denominator else np.nan
    kpis = pd.DataFrame({"Metric": [
        "Total Operational Cost", "Total API Requests", "Total Transactions",
        "Cost Per Request", "Cost Per Transaction", "Cost Per Customer-Day", "Cost Per GB"
    ], "Value": [
        total, unit["APIRequests"].sum(), unit["Transactions"].sum(),
        ratio_total("APIRequests"), ratio_total("Transactions"),
        ratio_total("ActiveCustomers"), ratio_total("DataProcessedGB")
    ], "TelemetryType": unit["TelemetryType"].iloc[0]})
    return export_reports({"daily_unit_economics": unit, "service_unit_economics": service, "unit_kpis": kpis}, UNIT_ECONOMICS_DIR if output_dir is None else output_dir)
