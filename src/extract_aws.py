import pandas as pd
from src.config import RAW_DATA_DIR

INPUT_FILE = RAW_DATA_DIR / "focus_data_table.csv.gz"
OUTPUT_FILE = RAW_DATA_DIR / "aws_new_data.csv"
TEMP_FILE = OUTPUT_FILE.with_suffix(".tmp")

total_records = 0

if not INPUT_FILE.exists():
    raise FileNotFoundError(INPUT_FILE)

if OUTPUT_FILE.exists():
    raise FileExistsError(OUTPUT_FILE)

if TEMP_FILE.exists():
    TEMP_FILE.unlink()

for chunk in pd.read_csv(
    INPUT_FILE,
    compression="gzip",
    chunksize=100000,
    dtype="string"
):

    aws_data = chunk[
        chunk["ProviderName"].str.strip().eq("AWS").fillna(False)
    ]

    if not aws_data.empty:

        aws_data.to_csv(
            TEMP_FILE,
            mode="a",
            header=not TEMP_FILE.exists(),
            index=False
        )

        total_records += len(aws_data)

        print(f"AWS records extracted: {total_records:,}")

if total_records == 0:
    raise ValueError("No AWS records found")

TEMP_FILE.replace(OUTPUT_FILE)

print("\nExtraction completed successfully")
print(f"Total AWS records: {total_records:,}")
print(f"Saved to: {OUTPUT_FILE}")