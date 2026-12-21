"""Execute both clouds with one command; existing main.py remains unchanged."""
import argparse
import logging
from pathlib import Path
from src.config import TELEMETRY_PATH
from src.multi_cloud import run_multicloud


def main():
    p = argparse.ArgumentParser(description="FinOpsFlow multi-cloud analytics")
    p.add_argument("--refresh-ingestion", action="store_true", help="Run existing AWS and Azure ingestion before analytics")
    p.add_argument("--aws-telemetry", type=Path, default=TELEMETRY_PATH)
    p.add_argument("--azure-telemetry", type=Path)
    p.add_argument("--demo-azure-telemetry", action="store_true")
    p.add_argument("--aws-real-telemetry", action="store_true")
    p.add_argument("--azure-real-telemetry", action="store_true")
    args = p.parse_args()
    if args.demo_azure_telemetry and (args.azure_telemetry or args.azure_real_telemetry):
        p.error("Demo Azure telemetry cannot be combined with a supplied or real telemetry flag")
    if args.azure_real_telemetry and not args.azure_telemetry:
        p.error("--azure-real-telemetry requires --azure-telemetry")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    if args.refresh_ingestion:
        from main import run_ingestion
        from src.azure_ingestion import ingest_azure_data
        run_ingestion()
        print("Azure ingestion:", ingest_azure_data())
    run_multicloud(
        aws_telemetry=args.aws_telemetry,
        azure_telemetry=args.azure_telemetry,
        demo_azure=args.demo_azure_telemetry,
        aws_synthetic=not args.aws_real_telemetry,
        azure_synthetic=not args.azure_real_telemetry
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Multi-cloud pipeline failed")
        raise SystemExit(1)
