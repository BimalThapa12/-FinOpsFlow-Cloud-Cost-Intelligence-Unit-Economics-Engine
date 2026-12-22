from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
REPORT_DIR = BASE_DIR / "outputs" / "reports"

MANDATORY_COLUMNS = [
    "BilledCost",
    "BillingAccountId",
    "BillingAccountName",
    "BillingCurrency",
    "BillingPeriodEnd",
    "BillingPeriodStart",
    "ChargeCategory",
    "ChargeClass",
    "ChargeDescription",
    "ChargePeriodEnd",
    "ChargePeriodStart",
    "ContractedCost",
    "EffectiveCost",
    "InvoiceIssuerName",
    "ListCost",
    "PricingQuantity",
    "PricingUnit",
    "ProviderName",
    "PublisherName",
    "ServiceCategory",
    "ServiceName"
]

NON_NULL_COLUMNS = [
    "BillingAccountId",
    "BillingCurrency",
    "ProviderName",
    "PublisherName",
    "InvoiceIssuerName",
    "ServiceName",
    "ServiceCategory",
    "ChargeCategory"
]

COST_COLUMNS = [
    "BilledCost",
    "EffectiveCost",
    "ListCost",
    "ContractedCost"
]

DATE_COLUMNS = [
    "BillingPeriodStart",
    "BillingPeriodEnd",
    "ChargePeriodStart",
    "ChargePeriodEnd"
]

VALID_CHARGE_CATEGORIES = [
    "Usage",
    "Purchase",
    "Tax",
    "Credit",
    "Adjustment"
]


def validate_focus(file_path, expected_provider):

    print(f"\nValidating: {file_path.name}")

    columns = pd.read_csv(file_path, nrows=0).columns

    missing_columns = [
        col for col in MANDATORY_COLUMNS
        if col not in columns
    ]

    if missing_columns:
        print("Missing mandatory columns:", missing_columns)
        return None

    errors = Counter()
    total_records = 0

    for chunk in pd.read_csv(
        file_path,
        usecols=MANDATORY_COLUMNS,
        chunksize=50_000,
        dtype=str,
        keep_default_na=False
    ):

        total_records += len(chunk)

        chunk = chunk.apply(lambda col: col.str.strip())

        # Mandatory non-null fields
        for col in NON_NULL_COLUMNS:

            errors[f"Missing_{col}"] += int(
                chunk[col].eq("").sum()
            )

        # Cost validation
        for col in COST_COLUMNS:

            values = pd.to_numeric(
                chunk[col], errors="coerce"
            )

            errors[f"Invalid_{col}"] += int(
                (~np.isfinite(values)).sum()
            )

        # Date validation
        dates = {}

        for col in DATE_COLUMNS:

            dates[col] = pd.to_datetime(
                chunk[col],
                format="mixed",
                errors="coerce",
                utc=True
            )

            errors[f"Invalid_{col}"] += int(
                dates[col].isna().sum()
            )

            errors[f"NonStandardFormat_{col}"] += int(
                (~chunk[col].str.fullmatch(
                    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z"
                )).sum()
            )

        # Date range consistency
        errors["InvalidBillingPeriod"] += int(
            (
                dates["BillingPeriodEnd"]
                <= dates["BillingPeriodStart"]
            ).sum()
        )

        errors["ReversedChargePeriod"] += int(
            (
                dates["ChargePeriodEnd"]
                < dates["ChargePeriodStart"]
            ).sum()
        )

        # Charge categories
        errors["InvalidChargeCategory"] += int(
            (
                ~chunk["ChargeCategory"].isin(
                    VALID_CHARGE_CATEGORIES
                )
            ).sum()
        )

        # Charge class
        errors["InvalidChargeClass"] += int(
            (
                ~chunk["ChargeClass"].isin(
                    ["", "Correction"]
                )
            ).sum()
        )

        # Currency format
        errors["InvalidCurrencyFormat"] += int(
            (
                ~chunk["BillingCurrency"].str.fullmatch(
                    r"[A-Z]{3}"
                )
            ).sum()
        )

        # Project-specific provider validation
        errors["IncorrectProvider"] += int(
            chunk["ProviderName"].ne(
                expected_provider
            ).sum()
        )

        # Conditional pricing validation
        pricing_required = (
            chunk["ChargeCategory"].isin(
                ["Usage", "Purchase"]
            )
            & chunk["ChargeClass"].ne("Correction")
        )

        quantity = pd.to_numeric(
            chunk["PricingQuantity"],
            errors="coerce"
        )

        errors["InvalidRequiredPricingQuantity"] += int(
            (
                pricing_required
                & ~np.isfinite(quantity)
            ).sum()
        )

        errors["MissingRequiredPricingUnit"] += int(
            (
                pricing_required
                & chunk["PricingUnit"].eq("")
            ).sum()
        )

        # Taxes must not contain pricing quantity or unit
        tax = chunk["ChargeCategory"].eq("Tax")

        errors["TaxWithPricingQuantity"] += int(
            (tax & chunk["PricingQuantity"].ne("")).sum()
        )

        errors["TaxWithPricingUnit"] += int(
            (tax & chunk["PricingUnit"].ne("")).sum()
        )

    report = pd.DataFrame([
        {
            "Dataset": file_path.name,
            "Rule": rule,
            "Violations": count,
            "Status": "PASS" if count == 0 else "FAIL"
        }
        for rule, count in errors.items()
    ])

    print(f"Total Records: {total_records:,}")
    print(report.to_string(index=False))

    failed_rules = (report["Status"] == "FAIL").sum()

    print(f"\nFailed Rules: {failed_rules}")

    return report


def main():

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    reports = []

    datasets = [
        (RAW_DIR / "aws_billing_focus.csv", "AWS"),
        (RAW_DIR / "azure_billing_focus.csv", "Microsoft")
    ]

    for path, provider in datasets:

        report = validate_focus(path, provider)

        if report is not None:
            reports.append(report)

    if reports:

        combined = pd.concat(reports, ignore_index=True)

        output_file = REPORT_DIR / "focus_validation.csv"

        combined.to_csv(output_file, index=False)

        print(f"\nReport saved: {output_file}")


if __name__ == "__main__":
    main()