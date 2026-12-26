import argparse
import logging

from src.billing_ingestion import ingest_billing_source
from src.config import RAW_DATA_DIR, PARQUET_DIR


def main():
    parser = argparse.ArgumentParser(
        description="Chunked AWS/Azure FOCUS billing ingestion to Parquet"
    )
    parser.add_argument(
        "--source",
        default=RAW_DATA_DIR / "focus_data_table.csv.gz",
        help="Source CSV or gzipped CSV",
    )
    parser.add_argument(
        "--output",
        default=PARQUET_DIR,
        help="Parquet output directory",
    )
    parser.add_argument(
        "--chunksize",
        type=int,
        default=100_000,
    )
    args = parser.parse_args()

    if args.chunksize < 1:
        parser.error("--chunksize must be greater than zero")

    report = ingest_billing_source(
        args.source,
        args.output,
        args.chunksize,
    )
    print("\nBILLING INGESTION REPORT")
    for key, value in report.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
