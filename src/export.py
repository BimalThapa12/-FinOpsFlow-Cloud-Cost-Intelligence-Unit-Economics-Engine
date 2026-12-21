import logging

from src.config import PARQUET_DIR
from src.database import get_connection

logger = logging.getLogger(__name__)


def export_parquet(file_hash):

    PARQUET_DIR.mkdir(parents=True, exist_ok=True)

    output_path = (
        PARQUET_DIR / f"aws_focus_{file_hash}.parquet"
    )

    with get_connection() as conn:

        # Verify source records
        source_count = conn.execute("""
            SELECT COUNT(*)
            FROM aws_focus_staging
            WHERE SourceFileHash = ?
        """, [file_hash]).fetchall()[0][0]

        if source_count == 0:
            raise ValueError("No staged records found")

        # Export staged data
        conn.execute("""
            COPY (
                SELECT *
                FROM aws_focus_staging
                WHERE SourceFileHash = ?
            )
            TO ?
            (FORMAT PARQUET, COMPRESSION ZSTD)
        """, [file_hash, str(output_path)]).fetchall()

        # Verify exported records
        exported_count = conn.execute("""
            SELECT COUNT(*)
            FROM read_parquet(?)
        """, [str(output_path)]).fetchall()[0][0]

        if source_count != exported_count:
            raise ValueError("Parquet record count mismatch")

    file_size = output_path.stat().st_size

    logger.info(
        f"Exported {exported_count:,} records to Parquet"
    )

    return {
        "Status": "Success",
        "ExportedRecords": exported_count,
        "FileName": output_path.name,
        "FileSizeKB": round(file_size / 1024, 2),
        "Compression": "ZSTD",
        "Path": str(output_path)
    }