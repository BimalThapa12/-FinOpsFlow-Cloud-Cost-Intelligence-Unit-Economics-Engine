import logging
import pandas as pd

from src.data_cleaning import clean_data
from src.validation import validate_data

from src.config import (
    initialize_directories,
    DATABASE_PATH,
    AWS_TABLE
)

from src.database import get_connection
from src.ingestion import ingest_data

from src.reconciliation import reconcile_data

from src.duplicate_detection import detect_duplicates

from src.reconciliation import compare_billing_periods

from src.storage import store_billing_data

from src.export import export_parquet

from src.reporting import generate_ingestion_report


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def main():

    print("=" * 50)
    print("FinOpsFlow Pipeline")
    print("=" * 50)

    initialize_directories()

    print(f"Database: {DATABASE_PATH}")

    # Stage 1: Database verification

    with get_connection() as conn:

        tables = conn.execute(
            "SHOW TABLES"
        ).df()

        print("\nAvailable Tables:")
        print(tables)

        total_records = conn.execute(
            f"SELECT COUNT(*) FROM {AWS_TABLE}"
        ).fetchone()[0]

        print(f"\nExisting AWS Records: {total_records:,}")

    # Stage 2: Source ingestion

    print("\nStarting AWS FOCUS ingestion")

    raw_data, file_hash = ingest_data()

    print(f"\nSource records: {len(raw_data):,}")
    print(f"Source columns: {len(raw_data.columns)}")
    print(f"File hash: {file_hash}")

    print("\nSource validation completed successfully")
    
        # Stage 3: Data cleaning

    print("\nStarting data cleaning")

    cleaned_data = clean_data(raw_data)

    # Stage 4: Data validation

    print("\nStarting data quality validation")

    valid_data, rejected_data, report = validate_data(
        cleaned_data
    )

    print("\nDATA QUALITY REPORT")

    report_df = pd.DataFrame(
        report.items(),
        columns=["Metric", "Value"]
    )

    print(report_df.to_string(index=False))

    print("\nData quality validation completed")
    
        # Stage 5: Database reconciliation

    print("\nStarting database reconciliation")

    comparison, schema_report, currency_report = (
        reconcile_data(valid_data)
    )

    print("\nDATASET COMPARISON")
    print(comparison.to_string(index=False))

    print("\nSCHEMA COMPARISON")

    for key, value in schema_report.items():
        print(f"{key}: {value}")

    print("\nCURRENCY COMPARISON")
    print(currency_report.to_string(index=False))

    print("\nDatabase reconciliation completed")
    
        # Stage 6: Duplicate detection

    print("\nStarting duplicate detection")

    duplicate_records, new_records, duplicate_report = (
        detect_duplicates(valid_data)
    )

    print("\nDUPLICATE DETECTION REPORT")

    for key, value in duplicate_report.items():
        print(f"{key}: {value}")

    print("\nDuplicate detection completed")
        # Stage 7: Billing period analysis

    print("\nBILLING PERIOD COMPARISON")

    period_report = compare_billing_periods(valid_data)

    print(period_report.to_string(index=False))
    
        # Stage 8: Transactional database ingestion

    print("\nStarting transactional ingestion")

    storage_report = store_billing_data(
        valid_data,
        file_hash
    )

    print("\nINGESTION STORAGE REPORT")

    for key, value in storage_report.items():
        print(f"{key}: {value}")
        
        # Stage 9: Automated Parquet export

    print("\nStarting Parquet export")

    parquet_report = export_parquet(file_hash)

    print("\nPARQUET EXPORT REPORT")

    for key, value in parquet_report.items():
        print(f"{key}: {value}")
    
        # Stage 10: Final ingestion reporting

    print("\nGenerating ingestion report")

    report_path = generate_ingestion_report(
        file_hash=file_hash,
        quality_report=report,
        schema_report=schema_report,
        duplicate_report=duplicate_report,
        period_report=period_report,
        storage_report=storage_report,
        parquet_report=parquet_report
    )

    print(f"\nReport saved: {report_path}")

    print("\n" + "=" * 50)
    print("FinOpsFlow Ingestion Pipeline Completed")
    print("=" * 50)


if __name__ == "__main__":
    main()