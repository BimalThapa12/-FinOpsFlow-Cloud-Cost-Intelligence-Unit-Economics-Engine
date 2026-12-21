
import pandas as pd
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from pathlib import Path
import time
import logging


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
PARQUET_DIR = BASE_DIR / "data" / "parquet"
LOG_DIR = BASE_DIR / "logs"

PARQUET_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

AWS_FILE = RAW_DIR / "aws_cur_mock.csv"
AZURE_FILE = RAW_DIR / "azure_billing_mock.csv"

AWS_OUTPUT = PARQUET_DIR / "aws_cur.parquet"
AZURE_OUTPUT = PARQUET_DIR / "azure_billing.parquet"

CHUNK_SIZE = 10000
COMPRESSION = "snappy"


# ==================================================
# 2. LOGGING CONFIGURATION
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "ingestion.log",
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


# ==================================================
# 3. PROVIDER CONFIGURATION
# ==================================================

AWS_CONFIG = {
    "id_columns": [
        "identity/LineItemId",
        "bill/PayerAccountId",
        "lineItem/UsageAccountId",
        "lineItem/ResourceId"
    ],
    "date_columns": [
        "bill/BillingPeriodStartDate",
        "bill/BillingPeriodEndDate",
        "lineItem/UsageStartDate",
        "lineItem/UsageEndDate"
    ],
    "numeric_columns": [
        "lineItem/UsageAmount",
        "lineItem/UnblendedRate",
        "lineItem/UnblendedCost"
    ],
    "quantity": "lineItem/UsageAmount",
    "rate": "lineItem/UnblendedRate",
    "cost": "lineItem/UnblendedCost",
    "nullable_columns": ["product/instanceType"]
}

AZURE_CONFIG = {
    "id_columns": [
        "BillingAccountId",
        "SubscriptionId",
        "ResourceId"
    ],
    "date_columns": [
        "BillingPeriodStartDate",
        "BillingPeriodEndDate",
        "Date"
    ],
    "numeric_columns": [
        "Quantity",
        "EffectivePrice",
        "CostInBillingCurrency"
    ],
    "quantity": "Quantity",
    "rate": "EffectivePrice",
    "cost": "CostInBillingCurrency",
    "nullable_columns": []
}


# ==================================================
# 4. DATA CLEANING
# ==================================================

def clean_data(df, config):

    # Convert identifiers to strings
    for col in config["id_columns"]:
        df[col] = df[col].astype("string")

    # Convert dates to datetime
    for col in config["date_columns"]:
        df[col] = pd.to_datetime(
            df[col],
            errors="coerce"
        )

    # Convert numerical columns
    for col in config["numeric_columns"]:
        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        ).astype("float64")

    # Convert remaining text columns to strings
    # Ensures consistent schema across batches
    for col in df.columns:
        if (
            col not in config["date_columns"]
            and col not in config["numeric_columns"]
        ):
            df[col] = df[col].astype("string")

    return df


# ==================================================
# 5. DATA VALIDATION
# ==================================================

def validate_data(df, config, provider):

    # Check missing values in required columns
    required_columns = [
        col for col in df.columns
        if col not in config["nullable_columns"]
    ]

    missing_mask = (
        df[required_columns].isna().any(axis=1)
    )

    # Check negative numerical values
    negative_mask = (
        df[config["numeric_columns"]] < 0
    ).any(axis=1)

    # Validate billing calculation
    calculated_cost = (
        df[config["quantity"]] *
        df[config["rate"]]
    )

    cost_mask = ~np.isclose(
        df[config["cost"]],
        calculated_cost,
        atol=0.000001,
        rtol=0
    )

    # Validate AWS billing dates
    if provider == "AWS":

        date_mask = (
            (
                df["lineItem/UsageStartDate"] >=
                df["lineItem/UsageEndDate"]
            ) |
            (
                df["lineItem/UsageStartDate"] <
                df["bill/BillingPeriodStartDate"]
            ) |
            (
                df["lineItem/UsageEndDate"] >
                df["bill/BillingPeriodEndDate"]
            )
        )

    # Validate Azure billing dates
    else:

        date_mask = (
            (
                df["Date"] <
                df["BillingPeriodStartDate"]
            ) |
            (
                df["Date"] >
                df["BillingPeriodEndDate"]
            )
        )

    # Combine all validation conditions
    invalid_mask = (
        missing_mask |
        negative_mask |
        cost_mask |
        date_mask
    )

    valid_df = df.loc[~invalid_mask].copy()
    invalid_df = df.loc[invalid_mask].copy()

    if len(invalid_df) > 0:

        logger.warning(
            f"{provider} - Invalid records: "
            f"{len(invalid_df)}"
        )

        logger.warning(
            f"Missing values: {missing_mask.sum()}, "
            f"Negative values: {negative_mask.sum()}, "
            f"Invalid costs: {cost_mask.sum()}, "
            f"Invalid dates: {date_mask.sum()}"
        )

    return valid_df, invalid_df


# ==================================================
# 6. CSV TO PARQUET INGESTION PIPELINE
# ==================================================

def ingest_billing_data(
    input_file,
    output_file,
    provider,
    config
):

    start_time = time.perf_counter()

    total_rows = 0
    valid_rows = 0
    invalid_rows = 0
    batch_count = 0

    source_cost = 0.0
    processed_cost = 0.0

    writer = None

    temp_file = output_file.with_suffix(".tmp")

    rejected_file = (
        LOG_DIR / f"{provider.lower()}_rejected.csv"
    )

    # Check whether source file exists
    if not input_file.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_file}"
        )

    # Remove rejected records from previous run
    if rejected_file.exists():
        rejected_file.unlink()

    logger.info("=" * 60)
    logger.info(f"Starting {provider} ingestion")
    logger.info(f"Source: {input_file}")
    logger.info(f"Output: {output_file}")

    try:

        # Read CSV in batches
        for chunk in pd.read_csv(
            input_file,
            chunksize=CHUNK_SIZE,
            dtype="string"
        ):

            batch_count += 1
            total_rows += len(chunk)

            # Clean data
            chunk = clean_data(chunk, config)

            source_cost += chunk[
                config["cost"]
            ].sum()

            # Validate data
            valid_chunk, invalid_chunk = validate_data(
                chunk,
                config,
                provider
            )

            valid_rows += len(valid_chunk)
            invalid_rows += len(invalid_chunk)

            # Save rejected records for investigation
            if not invalid_chunk.empty:

                invalid_chunk.to_csv(
                    rejected_file,
                    mode="a",
                    header=not rejected_file.exists(),
                    index=False
                )

            if not valid_chunk.empty:

                processed_cost += valid_chunk[
                    config["cost"]
                ].sum()

                # Convert DataFrame to Arrow table
                table = pa.Table.from_pandas(
                    valid_chunk,
                    preserve_index=False
                )

                # Initialize Parquet writer
                if writer is None:

                    writer = pq.ParquetWriter(
                        temp_file,
                        table.schema,
                        compression=COMPRESSION
                    )

                # Write current batch
                writer.write_table(table)

            logger.info(
                f"{provider} | "
                f"Batch: {batch_count} | "
                f"Read: {len(chunk)} | "
                f"Valid: {len(valid_chunk)} | "
                f"Rejected: {len(invalid_chunk)}"
            )

        # Close Parquet writer
        if writer is not None:
            writer.close()
            writer = None

        if valid_rows == 0:
            raise ValueError(
                f"No valid {provider} records found."
            )

        # Verify Parquet row count
        parquet_file = pq.ParquetFile(temp_file)

        parquet_rows = parquet_file.metadata.num_rows

        if parquet_rows != valid_rows:
            raise ValueError(
                "Parquet row count validation failed."
            )

        del parquet_file

        # Replace final file only after successful ingestion
        temp_file.replace(output_file)

    except Exception:

        logger.exception(
            f"{provider} ingestion failed"
        )

        if writer is not None:
            writer.close()

        if temp_file.exists():
            temp_file.unlink()

        raise

    # Calculate performance metrics
    elapsed_time = time.perf_counter() - start_time

    csv_size = input_file.stat().st_size / (1024 ** 2)

    parquet_size = (
        output_file.stat().st_size / (1024 ** 2)
    )

    compression_percentage = (
        (csv_size - parquet_size) / csv_size
    ) * 100

    rows_per_second = (
        total_rows / elapsed_time
        if elapsed_time > 0 else 0
    )

    # Display ingestion summary
    logger.info("=" * 60)
    logger.info(f"{provider} INGESTION SUMMARY")
    logger.info("=" * 60)

    logger.info(f"Total records: {total_rows:,}")
    logger.info(f"Valid records: {valid_rows:,}")
    logger.info(f"Rejected records: {invalid_rows:,}")
    logger.info(f"Total batches: {batch_count}")

    logger.info(
        f"Source cost: ${source_cost:,.4f}"
    )

    logger.info(
        f"Processed cost: ${processed_cost:,.4f}"
    )

    logger.info(
        f"CSV size: {csv_size:.2f} MB"
    )

    logger.info(
        f"Parquet size: {parquet_size:.2f} MB"
    )

    logger.info(
        f"Storage reduction: "
        f"{compression_percentage:.2f}%"
    )

    logger.info(
        f"Execution time: {elapsed_time:.2f} seconds"
    )

    logger.info(
        f"Processing speed: "
        f"{rows_per_second:,.0f} rows/second"
    )

    logger.info(
        f"Parquet row count: {parquet_rows:,}"
    )

    logger.info(
        f"{provider} ingestion completed successfully"
    )

    return {
        "Provider": provider,
        "TotalRows": total_rows,
        "ValidRows": valid_rows,
        "RejectedRows": invalid_rows,
        "Batches": batch_count,
        "SourceCost": source_cost,
        "ProcessedCost": processed_cost,
        "CSVSizeMB": round(csv_size, 2),
        "ParquetSizeMB": round(parquet_size, 2),
        "StorageReductionPercent": round(
            compression_percentage, 2
        ),
        "ExecutionTimeSeconds": round(elapsed_time, 2),
        "RowsPerSecond": round(rows_per_second, 2)
    }


# ==================================================
# 7. MAIN EXECUTION
# ==================================================

def main():

    pipeline_start = time.perf_counter()

    logger.info("FinOpsFlow Billing Ingestion Started")

    results = []

    # AWS ingestion
    aws_result = ingest_billing_data(
        input_file=AWS_FILE,
        output_file=AWS_OUTPUT,
        provider="AWS",
        config=AWS_CONFIG
    )

    results.append(aws_result)

    # Azure ingestion
    azure_result = ingest_billing_data(
        input_file=AZURE_FILE,
        output_file=AZURE_OUTPUT,
        provider="Azure",
        config=AZURE_CONFIG
    )

    results.append(azure_result)

    # Generate ingestion summary report
    summary = pd.DataFrame(results)

    summary.to_csv(
        LOG_DIR / "ingestion_summary.csv",
        index=False
    )

    total_time = (
        time.perf_counter() - pipeline_start
    )

    logger.info("=" * 60)
    logger.info("PIPELINE COMPLETED SUCCESSFULLY")

    logger.info(
        f"Total records processed: "
        f"{summary['TotalRows'].sum():,}"
    )

    logger.info(
        f"Total valid records: "
        f"{summary['ValidRows'].sum():,}"
    )

    logger.info(
        f"Total rejected records: "
        f"{summary['RejectedRows'].sum():,}"
    )

    logger.info(
        f"Total execution time: "
        f"{total_time:.2f} seconds"
    )

    print("\nINGESTION PERFORMANCE REPORT\n")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
