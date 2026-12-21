import duckdb
from src.config import RAW_DATA_DIR

INPUT_FILE = RAW_DATA_DIR / "aws_new_data.csv"
OUTPUT_FILE = RAW_DATA_DIR / "aws_new_data.parquet"

with duckdb.connect(":memory:") as conn:

    conn.execute("SET memory_limit = '2GB'")

    print("Converting AWS CSV to Parquet...")

    conn.execute("""
        COPY (
            SELECT *
            FROM read_csv_auto(?)
        )
        TO ?
        (FORMAT PARQUET, COMPRESSION ZSTD)
    """, [str(INPUT_FILE), str(OUTPUT_FILE)])

    print("Conversion completed successfully")

    print(conn.execute("""
        SELECT COUNT(*) AS TotalRecords
        FROM read_parquet(?)
    """, [str(OUTPUT_FILE)]).df())