import logging

from src.database import get_connection
from src.config import AWS_RAW_PATH

logger = logging.getLogger(__name__)


def store_billing_data(valid_data, file_hash):

    if valid_data.empty:
        raise ValueError("No valid records to store")

    with get_connection(read_only=False) as conn:

        conn.execute("BEGIN TRANSACTION")

        try:

            # Create ingestion history table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ingestion_history (
                    FileHash VARCHAR PRIMARY KEY,
                    FileName VARCHAR,
                    IngestedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    TotalRecords BIGINT,
                    StoredRecords BIGINT,
                    Status VARCHAR
                )
            """)

            # Check whether the file was already processed
            existing = conn.execute("""
            SELECT COUNT(*)
            FROM ingestion_history
            WHERE FileHash = ?
            """, [file_hash]).fetchall()[0][0]

            if existing > 0:

                conn.execute("COMMIT")

                logger.info(
                    "File already processed. Skipping ingestion."
                )

                return {
                    "Status": "Skipped",
                    "StoredRecords": 0,
                    "Reason": "File already processed"
                }

            # Prepare incoming records
            staging_data = valid_data.copy()

            staging_data["SourceFileHash"] = file_hash
            staging_data["SourceFileName"] = AWS_RAW_PATH.name

            conn.register("incoming_data", staging_data)

            # Create staging table with incoming schema
            conn.execute("""
                CREATE TABLE IF NOT EXISTS aws_focus_staging AS
                SELECT *
                FROM incoming_data
                WHERE FALSE
            """)

            # Store incoming data
            conn.execute("""
                INSERT INTO aws_focus_staging BY NAME
                SELECT *
                FROM incoming_data
            """)

            # Verify stored records
            stored_records = conn.execute("""
            SELECT COUNT(*)
            FROM aws_focus_staging
            WHERE SourceFileHash = ?
            """, [file_hash]).fetchall()[0][0]

            if stored_records != len(valid_data):
                raise ValueError(
                    "Stored record count does not match source"
                )

            # Record successful ingestion
            conn.execute("""
                INSERT INTO ingestion_history (
                    FileHash,
                    FileName,
                    TotalRecords,
                    StoredRecords,
                    Status
                )
                VALUES (?, ?, ?, ?, ?)
            """, [
                file_hash,
                AWS_RAW_PATH.name,
                len(valid_data),
                stored_records,
                "Staged"
            ])

            conn.unregister("incoming_data")

            conn.execute("COMMIT")

            logger.info(
                f"Successfully staged {stored_records:,} records"
            )

            return {
                "Status": "Staged",
                "StoredRecords": stored_records,
                "FileHash": file_hash
            }

        except Exception:

            conn.execute("ROLLBACK")

            logger.exception("Database ingestion failed")

            raise