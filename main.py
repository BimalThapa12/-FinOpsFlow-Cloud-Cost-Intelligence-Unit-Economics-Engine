"""FinOpsFlow AWS ingestion and analytics pipeline."""

import argparse
import logging
from pathlib import Path

from src.config import initialize_directories, TELEMETRY_PATH


def run_ingestion():

    from src.ingestion import ingest_data
    from src.data_cleaning import clean_data
    from src.validation import validate_data
    from src.reconciliation import (
        reconcile_data,
        compare_billing_periods
    )
    from src.duplicate_detection import detect_duplicates
    from src.storage import store_billing_data
    from src.export import export_parquet
    from src.reporting import generate_ingestion_report

    raw, file_hash = ingest_data()

    valid, rejected, quality = validate_data(
        clean_data(raw)
    )

    if valid.empty:
        raise ValueError("No valid incoming billing records")

    comparison, schema, currency = reconcile_data(valid)

    _, _, duplicates = detect_duplicates(valid)

    periods = compare_billing_periods(valid)

    print(
        "\nDATASET COMPARISON\n",
        comparison.to_string(index=False)
    )

    print(
        "\nCURRENCY COMPARISON\n",
        currency.to_string(index=False)
    )

    print(
        "\nBILLING PERIOD COMPARISON\n",
        periods.to_string(index=False)
    )

    print("\nDATA QUALITY\n", quality)

    print("\nPOTENTIAL DUPLICATES\n", duplicates)

    stored = store_billing_data(
        valid,
        file_hash
    )

    parquet = export_parquet(file_hash)

    report_path = generate_ingestion_report(
        file_hash=file_hash,
        quality_report=quality,
        schema_report=schema,
        duplicate_report=duplicates,
        period_report=periods,
        storage_report=stored,
        parquet_report=parquet
    )

    print("\nINGESTION STORAGE REPORT\n", stored)

    print("Parquet:", parquet)

    print("Report:", report_path)


def run_analytics(telemetry_path, synthetic):

    from src.analytics_common import load_snapshot
    from src.cost_analytics import generate_cost_analytics
    from src.anomaly_detection import detect_anomalies
    from src.unit_economics import calculate_unit_economics
    from src.cost_optimization import generate_recommendations
    from src.forecasting import forecast_costs

    snapshot = load_snapshot()

    analytics = generate_cost_analytics(snapshot)

    print(
        "\nOVERALL CLOUD COST KPIs\n",
        analytics["cost_kpis"].to_string(index=False)
    )

    anomalies = detect_anomalies(analytics)

    units = calculate_unit_economics(
        analytics,
        telemetry_path=telemetry_path,
        synthetic=synthetic
    )

    optimization = generate_recommendations(
        analytics,
        anomalies,
        units
    )

    forecasts = forecast_costs(analytics)

    result = {
        "ApprovedAWSRecords": len(snapshot),
        "DailyAnomalies": len(
            anomalies["daily_anomalies"]
        ),
        "ServiceAnomalies": len(
            anomalies["service_anomalies"]
        ),
        "Recommendations": len(
            optimization["cost_recommendations"]
        ),
        "ForecastDays": len(
            forecasts["cost_forecast"]
        )
    }

    print("\nANALYTICS SUMMARY\n", result)

    return result


def main():

    parser = argparse.ArgumentParser(
        description="FinOpsFlow automated AWS pipeline"
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "--analytics-only",
        action="store_true"
    )

    group.add_argument(
        "--ingestion-only",
        action="store_true"
    )

    parser.add_argument(
        "--telemetry",
        type=Path,
        default=TELEMETRY_PATH
    )

    parser.add_argument(
        "--real-telemetry",
        action="store_true",
        help="Use verified telemetry matching AWS billing data"
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    initialize_directories()

    if not args.analytics_only:
        run_ingestion()

    if not args.ingestion_only:

        run_analytics(
            args.telemetry,
            not args.real_telemetry
        )

    print("\nFinOpsFlow AWS pipeline completed successfully")


if __name__ == "__main__":

    try:
        main()

    except Exception:

        logging.exception("FinOpsFlow pipeline failed")

        raise SystemExit(1)