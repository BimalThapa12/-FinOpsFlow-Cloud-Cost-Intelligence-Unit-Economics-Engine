"""FinOpsFlow automated multi-cloud orchestration."""

import argparse
import logging
from pathlib import Path

from src.config import (
    initialize_directories,
    TELEMETRY_PATH
)

from src.multi_cloud import run_multicloud
from src.export_azure_parquet import export_azure_parquet


def main():

    parser = argparse.ArgumentParser(
        description="FinOpsFlow multi-cloud analytics"
    )

    parser.add_argument(
        "--refresh-ingestion",
        action="store_true",
        help="Run AWS and Azure ingestion before analytics"
    )

    parser.add_argument(
        "--aws-telemetry",
        type=Path,
        default=TELEMETRY_PATH
    )

    parser.add_argument(
        "--azure-telemetry",
        type=Path
    )

    parser.add_argument(
        "--demo-azure-telemetry",
        action="store_true"
    )

    parser.add_argument(
        "--aws-real-telemetry",
        action="store_true"
    )

    parser.add_argument(
        "--azure-real-telemetry",
        action="store_true"
    )

    args = parser.parse_args()

    # Validate telemetry configuration
    if args.demo_azure_telemetry and (
        args.azure_telemetry
        or args.azure_real_telemetry
    ):

        parser.error(
            "Demo Azure telemetry cannot be combined "
            "with supplied or real telemetry"
        )

    if (
        args.azure_real_telemetry
        and not args.azure_telemetry
    ):

        parser.error(
            "--azure-real-telemetry requires "
            "--azure-telemetry"
        )

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    initialize_directories()

    print("=" * 60)
    print("FinOpsFlow Multi-Cloud Intelligence Pipeline")
    print("=" * 60)

    # Optional ingestion
    if args.refresh_ingestion:

        from main import run_ingestion
        from src.azure_ingestion import ingest_azure_data

        print("\nStarting AWS ingestion...")

        run_ingestion()

        print("\nStarting Azure ingestion...")

        azure_report = ingest_azure_data()

        print("\nAZURE INGESTION REPORT")
        print(azure_report)

    # Automated Azure Parquet export
    print("\nStarting Azure Parquet export")

    export_azure_parquet()

    # Multi-cloud analytics
    print("\nStarting multi-cloud analytics")

    run_multicloud(
        aws_telemetry=args.aws_telemetry,
        azure_telemetry=args.azure_telemetry,
        demo_azure=args.demo_azure_telemetry,
        aws_synthetic=not args.aws_real_telemetry,
        azure_synthetic=not args.azure_real_telemetry
    )

    print("\n" + "=" * 60)

    print("FinOpsFlow multi-cloud pipeline completed successfully")

    print("=" * 60)


if __name__ == "__main__":

    try:

        main()

    except Exception:

        logging.exception("Multi-cloud pipeline failed")

        raise SystemExit(1)