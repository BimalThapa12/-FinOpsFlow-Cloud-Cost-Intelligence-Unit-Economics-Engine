import logging
import pandas as pd

from src.config import (
    AZURE_RAW_PATH,
    AZURE_TABLE,
    AZURE_CLEANED_PATH
)

from src.ingestion import calculate_file_hash
from src.data_cleaning import clean_data
from src.validation import validate_data
from src.database import get_connection


logger = logging.getLogger(__name__)


def ingest_azure_data():

    if not AZURE_RAW_PATH.exists():
        raise FileNotFoundError(AZURE_RAW_PATH)

    # Stage 1: File fingerprinting

    file_hash = calculate_file_hash(AZURE_RAW_PATH)

    # Stage 2: Read source data

    raw_data = pd.read_csv(
        AZURE_RAW_PATH,
        dtype="string",
        low_memory=False
    )

    print(f"Azure source records: {len(raw_data):,}")

    required_columns = {
        "ProviderName",
        "BillingCurrency",
        "BillingPeriodStart",
        "BillingPeriodEnd",
        "ChargePeriodStart",
        "ChargePeriodEnd",
        "ServiceName",
        "ChargeCategory",
        "BilledCost",
        "EffectiveCost",
        "ListCost",
        "ContractedCost",
        "RegionName",
        "ResourceId"
    }

    missing_columns = required_columns - set(raw_data.columns)

    if missing_columns:
        raise ValueError(
            f"Missing columns: {sorted(missing_columns)}"
        )

    # Stage 3: Clean and validate

    cleaned_data = clean_data(raw_data)

    valid_data, rejected_data, report = validate_data(
        cleaned_data
    )

    print("\nAZURE DATA QUALITY REPORT")

    for key, value in report.items():
        print(f"{key}: {value}")

    if valid_data.empty:
        raise ValueError("No valid Azure records")

    # Do not approve incomplete data automatically
    if not rejected_data.empty:
        rejected_path = AZURE_CLEANED_PATH.with_name(
            "azure_rejected_records.csv"
        )

        rejected_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        rejected_data.to_csv(rejected_path, index=False)

        raise ValueError(
            f"Azure contains rejected records. Review {rejected_path}"
        )

    if not valid_data["ProviderName"].eq("Microsoft").fillna(False).all():
        raise ValueError("Unexpected provider in Azure dataset")

    if not valid_data["BillingCurrency"].eq("USD").fillna(False).all():
        raise ValueError("Unexpected billing currency")

    # Stage 4: Save validated data

    AZURE_CLEANED_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temp_path = AZURE_CLEANED_PATH.with_suffix(".tmp")

    valid_data.to_csv(temp_path, index=False)
    temp_path.replace(AZURE_CLEANED_PATH)

    # Stage 5: Transactional database storage

    with get_connection(read_only=False) as conn:

        conn.register("azure_incoming", valid_data)

        conn.execute("BEGIN TRANSACTION").fetchall()

        try:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS azure_ingestion_history (
                    FileHash VARCHAR PRIMARY KEY,
                    FileName VARCHAR,
                    TotalRecords BIGINT,
                    IngestedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """).fetchall()

            existing_file = conn.execute("""
                SELECT COUNT(*)
                FROM azure_ingestion_history
                WHERE FileHash = ?
            """, [file_hash]).fetchall()[0][0]

            existing_table = conn.execute("""
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'main'
                  AND table_name = ?
            """, [AZURE_TABLE]).fetchall()[0][0]

            if existing_file:

                if not existing_table:
                    raise ValueError(
                        "Azure ingestion history exists but table is missing"
                    )

                conn.execute("COMMIT").fetchall()

                print("Azure file already processed")

                return {
                    "Status": "Skipped",
                    "StoredRecords": 0
                }

            if existing_table:
                raise ValueError(
                    "Azure table already exists. "
                    "Reconcile the new file before inserting."
                )

            conn.execute(f"""
                CREATE TABLE {AZURE_TABLE} AS
                SELECT * FROM azure_incoming
            """).fetchall()

            stored_records = conn.execute(f"""
                SELECT COUNT(*)
                FROM {AZURE_TABLE}
            """).fetchall()[0][0]

            if stored_records != len(valid_data):
                raise ValueError("Stored record count mismatch")

            conn.execute("""
                INSERT INTO azure_ingestion_history (
                    FileHash,
                    FileName,
                    TotalRecords
                )
                VALUES (?, ?, ?)
            """, [
                file_hash,
                AZURE_RAW_PATH.name,
                stored_records
            ]).fetchall()

            conn.execute("COMMIT").fetchall()

        except Exception:

            conn.execute("ROLLBACK").fetchall()
            raise

    return {
        "Status": "Success",
        "StoredRecords": stored_records,
        "FileHash": file_hash
    }


if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)

    result = ingest_azure_data()

    print("\nAZURE INGESTION REPORT")

    for key, value in result.items():
        print(f"{key}: {value}")