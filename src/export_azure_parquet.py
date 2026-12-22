from pathlib import Path
from uuid import uuid4

from src.database import get_connection


BASE_DIR = Path(__file__).resolve().parents[1]
PARQUET_DIR = BASE_DIR / "data" / "parquet"


def export_azure_parquet():

    PARQUET_DIR.mkdir(parents=True, exist_ok=True)

    output_file = PARQUET_DIR / "azure_focus_snapshot.parquet"

    temp_file = PARQUET_DIR / (
        f"azure_{uuid4().hex}.tmp.parquet"
    )

    sql_path = temp_file.as_posix().replace("'", "''")

    try:

        with get_connection(read_only=True) as conn:

            total_records = conn.execute("""
                SELECT COUNT(*) FROM azure_focus
            """).fetchall()[0][0]

            print("Starting Azure Parquet export...")

            conn.execute(f"""
                COPY (
                    SELECT * FROM azure_focus
                )
                TO '{sql_path}'
                (
                    FORMAT PARQUET,
                    COMPRESSION ZSTD
                )
            """).fetchall()

            exported_records = conn.execute("""
                SELECT COUNT(*)
                FROM read_parquet(?)
            """, [str(temp_file)]).fetchall()[0][0]

            if exported_records != total_records:
                raise ValueError("Parquet record count mismatch")

        temp_file.replace(output_file)

        report = {
            "Status": "Success",
            "Provider": "Azure",
            "SourceRecords": total_records,
            "ExportedRecords": exported_records,
            "Compression": "ZSTD",
            "FileSizeMB": round(
                output_file.stat().st_size / 1024**2, 2
            ),
            "Path": str(output_file)
        }

        print("\nAZURE PARQUET EXPORT REPORT")

        for key, value in report.items():
            print(f"{key}: {value}")

        return report

    finally:

        if temp_file.exists():
            temp_file.unlink()


if __name__ == "__main__":
    export_azure_parquet()