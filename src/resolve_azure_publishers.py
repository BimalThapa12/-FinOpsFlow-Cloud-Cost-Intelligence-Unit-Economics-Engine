from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

NORMALIZED_DIR = BASE_DIR / "data" / "normalized"
REPORT_DIR = BASE_DIR / "outputs" / "reports"

INPUT_FILE = NORMALIZED_DIR / "azure_focus_normalized.csv"
OUTPUT_FILE = NORMALIZED_DIR / "azure_focus_enriched.csv"

keys = ["ServiceName", "ResourceType", "SkuId"]

# Build reference mapping using known publishers
reference = pd.read_csv(
    INPUT_FILE,
    usecols=keys + ["PublisherName"],
    dtype=str,
    keep_default_na=False
)

reference = reference.apply(lambda col: col.str.strip())

known = reference[
    reference["PublisherName"].ne("")
    & reference["SkuId"].ne("")
]

mapping = (
    known.groupby(keys)["PublisherName"]
    .agg(["nunique", "first"])
    .reset_index()
)

# Only use unambiguous matches
unique_mapping = mapping[mapping["nunique"].eq(1)]

lookup = unique_mapping.set_index(keys)["first"].to_dict()

resolved = 0
unresolved = 0
total_records = 0
audit_records = []

temp_file = OUTPUT_FILE.with_suffix(".tmp")

for chunk in pd.read_csv(
    INPUT_FILE,
    chunksize=50_000,
    dtype=str,
    keep_default_na=False
):

    missing = chunk["PublisherName"].str.strip().eq("")

    for idx in chunk.index[missing]:

        key = tuple(
            chunk.at[idx, col].strip()
            for col in keys
        )

        publisher = lookup.get(key) if key[2] else None

        if publisher:

            chunk.at[idx, "PublisherName"] = publisher
            resolved += 1
            status = "InferredFromMatchingSKU"

        else:

            unresolved += 1
            status = "Unresolved"

        audit_records.append({
            "RecordNumber": idx + 1,
            "ServiceName": key[0],
            "ResourceType": key[1],
            "SkuId": key[2],
            "PublisherName": publisher or "",
            "ResolutionStatus": status
        })

    chunk.to_csv(
        temp_file,
        mode="w" if total_records == 0 else "a",
        header=total_records == 0,
        index=False
    )

    total_records += len(chunk)

temp_file.replace(OUTPUT_FILE)

REPORT_DIR.mkdir(parents=True, exist_ok=True)

pd.DataFrame(audit_records).to_csv(
    REPORT_DIR / "publisher_resolution_audit.csv",
    index=False
)

print("\nPUBLISHER RESOLUTION REPORT")

print(f"Total Records: {total_records:,}")
print(f"Inferred Publishers: {resolved:,}")
print(f"Unresolved Publishers: {unresolved:,}")
print(f"Remaining Missing Percentage: "
      f"{unresolved / total_records * 100:.2f}%")

print(f"\nSaved to: {OUTPUT_FILE}")