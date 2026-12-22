from pathlib import Path
from itertools import zip_longest

import pandas as pd

from src.focus_validation import validate_focus

BASE_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = BASE_DIR / "data" / "raw"
NORMALIZED_DIR = BASE_DIR / "data" / "normalized"
REPORT_DIR = BASE_DIR / "outputs" / "reports"

CHECK_COLUMNS = [
    "ProviderName",
    "BillingAccountId",
    "BillingCurrency",
    "BilledCost",
    "EffectiveCost",
    "ListCost",
    "ContractedCost"
]


def reconcile(source, normalized):

    options = {
        "usecols": CHECK_COLUMNS,
        "dtype": str,
        "keep_default_na": False,
        "chunksize": 50_000
    }

    total_records = 0

    for original, updated in zip_longest(
        pd.read_csv(source, **options),
        pd.read_csv(normalized, **options)
    ):

        if original is None or updated is None:
            raise ValueError("Record count mismatch")

        if not original[CHECK_COLUMNS].reset_index(
            drop=True
        ).equals(
            updated[CHECK_COLUMNS].reset_index(drop=True)
        ):
            raise ValueError("Billing data mismatch")

        total_records += len(original)

    print(f"\nRECONCILIATION: {normalized.name}")
    print(f"Records Verified: {total_records:,}")
    print("Record Count Match: PASS")
    print("Billing Costs Preserved: PASS")
    print("Account and Currency Match: PASS")


def main():

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    datasets = [
        (
            RAW_DIR / "aws_billing_focus.csv",
            NORMALIZED_DIR / "aws_focus_normalized.csv",
            "AWS"
        ),
        (
            RAW_DIR / "azure_billing_focus.csv",
            NORMALIZED_DIR / "azure_focus_enriched.csv",
            "Microsoft"
        )
    ]

    reports = []

    for source, normalized, provider in datasets:

        reconcile(source, normalized)

        report = validate_focus(normalized, provider)

        if report is not None:
            reports.append(report)

    if reports:

        combined = pd.concat(reports, ignore_index=True)

        combined.to_csv(
            REPORT_DIR / "final_focus_audit.csv",
            index=False
        )

        print("\nREMAINING VALIDATION ISSUES")

        print(
            combined[combined["Status"] == "FAIL"]
            .to_string(index=False)
        )

    print("\nFinal normalization audit completed")


if __name__ == "__main__":
    main()