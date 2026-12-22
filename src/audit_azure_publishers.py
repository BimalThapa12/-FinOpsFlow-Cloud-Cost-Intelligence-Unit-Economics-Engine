from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

FILE_PATH = (
    BASE_DIR / "data" / "normalized"
    / "azure_focus_normalized.csv"
)

REPORT_DIR = BASE_DIR / "outputs" / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

columns = [
    "ProviderName",
    "PublisherName",
    "ServiceName",
    "ServiceCategory",
    "ResourceType",
    "SkuId"
]

df = pd.read_csv(
    FILE_PATH,
    usecols=columns,
    dtype=str,
    keep_default_na=False
)

df = df.apply(lambda col: col.str.strip())

missing = df[df["PublisherName"].eq("")]
known = df[df["PublisherName"].ne("")]

print("\nPUBLISHER QUALITY REPORT")

print(f"Total records: {len(df):,}")
print(f"Known publishers: {len(known):,}")
print(f"Missing publishers: {len(missing):,}")

print("\nMISSING PUBLISHERS BY SERVICE")

print(
    missing.groupby(
        ["ServiceName", "ServiceCategory"]
    ).size().reset_index(
        name="MissingRecords"
    ).to_string(index=False)
)

# Find publisher candidates using matching service and SKU
keys = ["ServiceName", "ResourceType", "SkuId"]

reference = (
    known[known["SkuId"].ne("")]
    .groupby(keys)["PublisherName"]
    .agg(
        CandidateCount="nunique",
        PublisherCandidates=lambda values:
            " | ".join(sorted(set(values)))
    )
    .reset_index()
)

audit = missing.merge(
    reference,
    on=keys,
    how="left"
)

audit["CandidateCount"] = (
    audit["CandidateCount"].fillna(0).astype(int)
)

print("\nPUBLISHER MATCH SUMMARY")

print(
    audit["CandidateCount"]
    .value_counts()
    .sort_index()
)

audit.to_csv(
    REPORT_DIR / "azure_publisher_audit.csv",
    index=False
)

print("\nPublisher audit completed")