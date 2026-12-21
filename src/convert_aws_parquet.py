import duckdb
from src.config import RAW_DATA_DIR

INPUT_FILE = RAW_DATA_DIR / "aws_new_data.csv"
OUTPUT_FILE = RAW_DATA_DIR / "aws_new_data.parquet"

if not INPUT_FILE.exists():
    raise FileNotFoundError(INPUT_FILE)

with duckdb.connect(":memory:") as conn:

    conn.execute("SET memory_limit = '2GB'")
    conn.execute("SET threads = 4")

    print("Converting AWS CSV to Parquet...")

    conn.execute("""
        COPY (
            SELECT *
            FROM read_csv_auto(?)
        )
        TO ?
        (FORMAT PARQUET, COMPRESSION ZSTD)
    """, [str(INPUT_FILE), str(OUTPUT_FILE)])

    total_records = conn.execute("""
        SELECT COUNT(*)
        FROM read_parquet(?)
    """, [str(OUTPUT_FILE)]).fetchall()[0][0]

    print("\nConversion completed successfully")
    print(f"Total records: {total_records:,}")
    print(f"CSV size: {INPUT_FILE.stat().st_size / 1024**2:.2f} MB")
    print(f"Parquet size: {OUTPUT_FILE.stat().st_size / 1024**2:.2f} MB")
    print(f"Saved to: {OUTPUT_FILE}")