import pandas as pd

from src.config import RAW_DATA_DIR

INPUT_FILE = RAW_DATA_DIR / "focus_data_table.csv.gz"
OUTPUT_FILE = RAW_DATA_DIR / "azure_billing_focus.csv"
TEMP_FILE = OUTPUT_FILE.with_suffix(".tmp")

total_records = 0

if TEMP_FILE.exists():
    TEMP_FILE.unlink()

for chunk in pd.read_csv(
    INPUT_FILE,
    compression="gzip",
    chunksize=100000,
    dtype="string"
):

    azure_data = chunk[
        chunk["ProviderName"].str.contains(
            "Microsoft|Azure",
            case=False,
            na=False
        )
    ]

    if not azure_data.empty:

        azure_data.to_csv(
            TEMP_FILE,
            mode="a",
            header=not TEMP_FILE.exists(),
            index=False
        )

        total_records += len(azure_data)

        print(f"Azure records extracted: {total_records:,}")

if total_records == 0:
    raise ValueError("No Microsoft Azure records found")

TEMP_FILE.replace(OUTPUT_FILE)

print("\nExtraction completed successfully")
print(f"Total Azure records: {total_records:,}")
print(f"Saved to: {OUTPUT_FILE}")