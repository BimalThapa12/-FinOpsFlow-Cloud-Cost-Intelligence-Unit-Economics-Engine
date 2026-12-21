"""Provider-separated analytics plus comparable billing-period summaries."""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from src.config import OUTPUT_DIR, TELEMETRY_PATH
from src.analytics_common import load_billing_snapshot, export_reports
from src.cost_analytics import generate_cost_analytics
from src.anomaly_detection import detect_anomalies
from src.unit_economics import calculate_unit_economics
from src.cost_optimization import generate_recommendations
from src.forecasting import forecast_costs

LOGGER = logging.getLogger(__name__)
MULTICLOUD_DIR = OUTPUT_DIR / "multicloud"
PROVIDER_LABELS = {"AWS": "AWS", "Microsoft": "Azure"}


def generate_demo_telemetry(analytics, path):
    """Generate independent, reproducible demonstration activity, not real usage."""
    dates = analytics["operational_cost"]["BillingDate"].sort_values()
    rng = np.random.default_rng(123)
    n = len(dates)
    telemetry = pd.DataFrame({
        "BillingDate": dates.to_numpy(),
        "APIRequests": rng.integers(10_000, 50_001, n),
        "ActiveCustomers": rng.integers(500, 2_001, n),
        "Transactions": rng.integers(100, 1_001, n),
        "DataProcessedGB": rng.uniform(20, 150, n).round(2),
    })
    telemetry["Revenue"] = (telemetry["Transactions"] * rng.uniform(2, 10, n)).round(2)
    path.parent.mkdir(parents=True, exist_ok=True)
    telemetry.to_csv(path, index=False)
    return path


def provider_reports(snapshot, periods, provider, root, telemetry_path=None,
                     telemetry_synthetic=True, generate_demo=False):
    label = PROVIDER_LABELS[provider]
    folder = root / label.lower()
    a = generate_cost_analytics(snapshot, output_dir=folder / "analytics", provider=provider)
    anomaly = detect_anomalies(a, output_dir=folder / "anomalies")
    units = None
    if generate_demo:
        telemetry_path = generate_demo_telemetry(a, folder / "inputs" / "synthetic_telemetry.csv")
        telemetry_synthetic = True
    if telemetry_path is not None:
        telemetry_path = Path(telemetry_path)
        if not telemetry_path.exists():
            raise FileNotFoundError(f"Missing {label} telemetry: {telemetry_path}")
        units = calculate_unit_economics(
            a, telemetry_path=telemetry_path, synthetic=telemetry_synthetic,
            output_dir=folder / "unit_economics")
    rec = generate_recommendations(a, anomaly, units, output_dir=folder / "optimization")
    forecast = None
    forecast_error = None
    # Forecast requires consecutive historical days; report insufficient coverage explicitly.
    try:
        forecast = forecast_costs(a, output_dir=folder / "forecasts")
    except ValueError as exc:
        if "Forecast requires at least 14 consecutive days" not in str(exc):
            raise
        forecast_error = str(exc)
        LOGGER.warning("%s forecast not produced: %s", label, forecast_error)
    export_reports({"billing_periods": periods}, folder / "analytics")
    kpi = a["cost_kpis"].copy()
    kpi.insert(0, "Provider", label)
    kpi["DailyAnomalies"] = len(anomaly["daily_anomalies"])
    kpi["ServiceAnomalies"] = len(anomaly["service_anomalies"])
    kpi["Recommendations"] = len(rec["cost_recommendations"])
    kpi["ForecastDays"] = len(forecast["cost_forecast"]) if forecast else 0
    kpi["UnitEconomicsStatus"] = (
        "Synthetic demonstration" if units is not None and telemetry_synthetic
        else "User-provided (unverified)" if units is not None
        else "Not evaluated: no independent telemetry"
    )
    kpi["ForecastStatus"] = "Generated" if forecast else forecast_error
    return {"kpi": kpi, "periods": periods, "analytics": a,
            "anomalies": anomaly, "recommendations": rec, "unit_economics": units,
            "forecast": forecast}


def compare_reports(reports, directory):
    kpis = pd.concat([r["kpi"] for r in reports.values()], ignore_index=True)
    periods = [r["periods"].reset_index(drop=True) for r in reports.values()]
    comparable = len(periods) > 1 and all(
        len(p) == 1 and p.equals(periods[0]) for p in periods
    ) and len(kpis["BillingCurrency"].unique()) == 1
    summary = pd.DataFrame([{
        "ComparableBillingPeriods": comparable,
        "BillingCurrency": kpis["BillingCurrency"].iloc[0] if comparable else None,
        "BillingPeriodStart": periods[0].iloc[0]["BillingPeriodStart"] if comparable else None,
        "BillingPeriodEnd": periods[0].iloc[0]["BillingPeriodEnd"] if comparable else None,
        "TotalRecords": int(kpis["TotalRecords"].sum()) if comparable else None,
        "TotalBilledCost": kpis["TotalBilledCost"].sum() if comparable else None,
        "TotalEffectiveCost": kpis["TotalEffectiveCost"].sum() if comparable else None
    }])
    def combined_table(key):
        frames = []
        for name, result in reports.items():
            t = result["analytics"][key].copy()
            t.insert(0, "Provider", PROVIDER_LABELS[name])
            frames.append(t)
        return pd.concat(frames, ignore_index=True)
    # Keep provider identity. Never group resources/services across providers.
    return export_reports({
        "provider_kpis": kpis,
        "combined_summary": summary,
        "provider_daily_cost": combined_table("daily_cost"),
        "provider_service_cost": combined_table("service_cost"),
        "provider_region_cost": combined_table("region_cost"),
        "provider_charge_category": combined_table("charge_category"),
    }, directory)


def run_multicloud(aws_telemetry=TELEMETRY_PATH, azure_telemetry=None,
                   demo_azure=False, aws_synthetic=True, azure_synthetic=True,
                   output_root=MULTICLOUD_DIR, loader=load_billing_snapshot):
    if azure_telemetry is not None and demo_azure:
        raise ValueError("Choose either a supplied Azure telemetry file or the demo generator")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    root = output_root / "runs" / stamp
    reports = {}
    for name in PROVIDER_LABELS:
        LOGGER.info("Reading approved %s snapshot", PROVIDER_LABELS[name])
        snapshot, periods = loader(name)
        reports[name] = provider_reports(
            snapshot, periods, name, root,
            telemetry_path=aws_telemetry if name == "AWS" else azure_telemetry,
            telemetry_synthetic=aws_synthetic if name == "AWS" else azure_synthetic,
            generate_demo=name == "Microsoft" and demo_azure
        )
        del snapshot
    comparison = compare_reports(reports, root / "comparison")
    manifest = {
        "run": stamp, "relative_path": f"runs/{stamp}",
        "providers": ["AWS", "Azure"],
        "completed_at": datetime.now(timezone.utc).isoformat()
    }
    # Publish only once both providers and all mandatory reports finish.
    pointer = output_root / "latest.json"
    temp = pointer.with_suffix(".tmp")
    temp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    temp.replace(pointer)
    print("\nMULTI-CLOUD PROVIDER SUMMARY")
    print(comparison["provider_kpis"].to_string(index=False))
    print("\nCOMBINED BILLING SUMMARY")
    print(comparison["combined_summary"].to_string(index=False))
    print(f"\nMulti-cloud reports published: {root}")
    return comparison
