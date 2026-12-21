"""Rule-based recommendations; observed cost is not estimated savings."""
import pandas as pd
from src.config import (OPTIMIZATION_DIR, COST_SHARE_THRESHOLD,
                        EFFICIENCY_THRESHOLD, HIGH_PRIORITY_EXCESS_COST)
from src.analytics_common import export_reports


def generate_recommendations(analytics, anomaly_reports, unit_reports=None, output_dir=None):
    findings = []
    def add(category, service, priority, cost, date, finding, action, basis):
        findings.append({
            "Category": category, "Service": service, "Priority": priority,
            "ObservedCostUSD": cost, "BillingDate": date, "Finding": finding,
            "Recommendation": action, "EvidenceBasis": basis
        })
    for row in analytics["cost_concentration"].itertuples(index=False):
        if row.CostSharePercentage >= COST_SHARE_THRESHOLD:
            add("Cost Concentration", row.ServiceName, "High", row.UsageCost, None,
                f"{row.CostSharePercentage:.2f}% of usage effective cost",
                "Review utilization, pricing plans and workload demand; validate before changing resources.",
                "AWS usage effective cost")
    for row in anomaly_reports["service_anomalies"].itertuples(index=False):
        add("Cost Anomaly", row.ServiceName,
            "High" if row.ExcessCost >= HIGH_PRIORITY_EXCESS_COST else "Medium",
            row.ExcessCost, row.BillingDate, f"Excess billed usage cost: USD {row.ExcessCost:.2f}",
            "Inspect charge descriptions, resources and deployment/usage changes on this date.",
            "AWS rolling billed usage baseline")
    for row in (unit_reports["daily_unit_economics"].itertuples(index=False) if unit_reports is not None else []):
        if pd.notna(row.EfficiencyScore) and row.EfficiencyScore < EFFICIENCY_THRESHOLD:
            add("Cost Efficiency", "Application Infrastructure", "Medium",
                row.UsageEffectiveCost, row.BillingDate, f"Efficiency score: {row.EfficiencyScore:.2f}",
                "Check transaction volume and scaling; verify against actual application telemetry before action.",
                row.TelemetryType)
    result = pd.DataFrame(findings, columns=[
        "Category", "Service", "Priority", "ObservedCostUSD", "BillingDate", "Finding", "Recommendation", "EvidenceBasis"
    ])
    result["PriorityRank"] = result["Priority"].map({"High": 1, "Medium": 2, "Low": 3})
    result = result.sort_values(["PriorityRank", "ObservedCostUSD"], ascending=[True, False]).reset_index(drop=True)
    return export_reports({"cost_recommendations": result}, OPTIMIZATION_DIR if output_dir is None else output_dir)
