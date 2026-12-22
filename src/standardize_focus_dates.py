from pathlib import Path
import pandas as pd

from src.focus_validation import validate_focus


BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw"
NORMALIZED_DIR = BASE_DIR / "data" / "normalized"
REPORT_DIR = BASE_DIR / "outputs" / "reports"

DATE_COLUMNS = [
    "BillingPeriodStart",
    "BillingPeriodEnd",
    "ChargePeriodStart",
    "ChargePeriodEnd"
]


def standardize_dates(input_file, output_file):

    temp_file = output_file.with_suffix(".tmp")
    total_records = 0

    for chunk in pd.read_csv(
        input_file,
        chunksize=50_000,
        dtype=str,
        keep_default_na=False
    ):

        for col in DATE_COLUMNS:

            dates = pd.to_datetime(
                chunk[col],
                format="mixed",
                errors="coerce",
                utc=True
            )

            if dates.isna().any():
                raise ValueError(f"Invalid dates in {col}")

            if dates.ne(dates.dt.floor("s")).any():
                raise ValueError(
                    f"Sub-second timestamps found in {col}"
                )

            chunk[col] = dates.dt.strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )

        chunk.to_csv(
            temp_file,
            mode="w" if total_records == 0 else "a",
            header=total_records == 0,
            index=False
        )

        total_records += len(chunk)

    temp_file.replace(output_file)

    print(f"\nNormalized: {output_file.name}")
    print(f"Total records: {total_records:,}")

    return output_file


def main():

    NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    datasets = [
        ("aws_billing_focus.csv", "aws_focus_normalized.csv", "AWS"),
        (
            "azure_billing_focus.csv",
            "azure_focus_normalized.csv",
            "Microsoft"
        )
    ]

    reports = []

    for source, destination, provider in datasets:

        output = standardize_dates(
            RAW_DIR / source,
            NORMALIZED_DIR / destination
        )

        report = validate_focus(output, provider)

        if report is not None:
            reports.append(report)

    if reports:

        pd.concat(reports, ignore_index=True).to_csv(
            REPORT_DIR / "focus_validation_after_normalization.csv",
            index=False
        )

    print("\nTimestamp normalization completed")


if __name__ == "__main__":
    main()