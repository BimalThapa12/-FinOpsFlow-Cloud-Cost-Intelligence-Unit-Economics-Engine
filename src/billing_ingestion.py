import hashlib
import json
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


REQUIRED_COLUMNS = [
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
]

def calculate_file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_source_columns(columns):
    missing = [column for column in REQUIRED_COLUMNS if column not in columns]
    if missing:
        raise ValueError(f"Missing required FOCUS columns: {missing}")


def ingest_billing_source(source_path, output_dir, chunksize=100_000):
    source_path = Path(source_path)
    output_dir = Path(output_dir)

    if not source_path.exists():
        raise FileNotFoundError(source_path)

    output_dir.mkdir(parents=True, exist_ok=True)

    writers = {}
    temp_paths = {}
    output_paths = {}
    counts = {"AWS": 0, "Azure": 0}

    compression = "gzip" if source_path.suffix.lower() == ".gz" else None

    try:
        reader = pd.read_csv(
            source_path,
            compression=compression,
            chunksize=chunksize,
            dtype="string",
            low_memory=False,
        )
        for chunk_number, chunk in enumerate(reader):
            if chunk_number == 0:
                validate_source_columns(chunk.columns)

            chunk["ProviderName"] = chunk["ProviderName"].fillna("").str.strip()
            chunk["BillingCurrency"] = chunk["BillingCurrency"].fillna("").str.strip()

            for output_provider in ("aws", "azure"):
                provider_label = "Azure" if output_provider == "azure" else "AWS"
                if output_provider == "azure":
                    provider_mask = chunk["ProviderName"].isin(["Microsoft", "Azure"])
                else:
                    provider_mask = chunk["ProviderName"].eq("AWS")

                provider_chunk = chunk.loc[provider_mask].copy()
                if provider_chunk.empty:
                    continue

                if not provider_chunk["BillingCurrency"].eq("USD").all():
                    raise ValueError(f"{provider_label} input contains a non-USD currency")

                counts[provider_label] += len(provider_chunk)

                if output_provider not in writers:
                    temp_path = output_dir / f".{output_provider}_billing_{calculate_file_hash(source_path)}.tmp.parquet"
                    output_path = output_dir / f"{output_provider}_billing_focus.parquet"
                    temp_paths[output_provider] = temp_path
                    output_paths[output_provider] = output_path

                    table = pa.Table.from_pandas(provider_chunk, preserve_index=False)
                    writers[output_provider] = pq.ParquetWriter(
                        temp_path,
                        table.schema,
                        compression="zstd",
                    )

                writer = writers[output_provider]
                table = pa.Table.from_pandas(
                    provider_chunk,
                    preserve_index=False,
                    schema=writer.schema,
                )
                writer.write_table(table)

        if counts["AWS"] == 0 and counts["Azure"] == 0:
            raise ValueError("No AWS or Azure records found")

        for writer in writers.values():
            writer.close()

        reports = {
            "SourceFile": str(source_path),
            "SourceFileHash": calculate_file_hash(source_path),
            "Chunksize": chunksize,
        }

        for provider_key in writers:
            temp_path = temp_paths[provider_key]
            output_path = output_paths[provider_key]

            output_path.unlink(missing_ok=True)
            temp_path.replace(output_path)

            exported_records = pq.ParquetFile(output_path).metadata.num_rows
            provider_label = "Azure" if provider_key == "azure" else "AWS"
            if exported_records != counts[provider_label]:
                raise ValueError(
                    f"{provider_label} Parquet record count mismatch"
                )

            reports[f"{provider_label}Records"] = exported_records
            reports[f"{provider_label}Parquet"] = str(output_path)

        report_path = output_dir / "billing_ingestion_report.json"
        report_path.write_text(json.dumps(reports, indent=2), encoding="utf-8")
        reports["Report"] = str(report_path)
        return reports

    finally:
        if "reader" in locals():
            reader.close()
        for writer in writers.values():
            try:
                writer.close()
            except Exception:
                pass
        for temp_path in temp_paths.values():
            if temp_path.exists():
                temp_path.unlink()
