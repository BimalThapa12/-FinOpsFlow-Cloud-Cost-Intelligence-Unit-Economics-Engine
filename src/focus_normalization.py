from pathlib import Path
from decimal import Decimal

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "outputs" / "normalization_demo"


def parse_cost(value):
    cost = Decimal(str(value))

    if not cost.is_finite():
        raise ValueError("Invalid cost value")

    return cost


def normalize_aws(row):

    # Currently supports ordinary EC2 on-demand usage
    if (
        row["lineItem/LineItemType"] != "Usage"
        or row["pricing/term"] != "OnDemand"
        or row["lineItem/ProductCode"] != "AmazonEC2"
        or row["lineItem/Operation"] != "RunInstances"
    ):
        raise ValueError("Unsupported AWS charge type")

    net_cost = row.get("lineItem/NetUnblendedCost")

    cost = parse_cost(
        net_cost if net_cost not in (None, "")
        else row["lineItem/UnblendedCost"]
    )

    return {
        "ProviderName": "AWS",
        "BillingAccountId": row["bill/PayerAccountId"],
        "SubAccountId": row["lineItem/UsageAccountId"],
        "BillingCurrency": row["lineItem/CurrencyCode"],
        "ChargePeriodStart": pd.to_datetime(
            row["lineItem/UsageStartDate"], utc=True
        ),
        "ChargePeriodEnd": pd.to_datetime(
            row["lineItem/UsageEndDate"], utc=True
        ),
        "ServiceName": "Amazon Elastic Compute Cloud",
        "ServiceCategory": "Compute",
        "ResourceId": row["lineItem/ResourceId"],
        "ChargeCategory": "Usage",
        "BilledCost": cost,
        "EffectiveCost": cost
    }


def normalize_azure(row):

    # Currently supports ordinary virtual machine usage
    if (
        row["chargeType"] != "Usage"
        or row["pricingModel"] != "OnDemand"
        or row["meterCategory"] != "Virtual Machines"
    ):
        raise ValueError("Unsupported Azure charge type")

    cost = parse_cost(row["costInBillingCurrency"])
    start_date = pd.to_datetime(row["date"], utc=True)

    return {
        "ProviderName": "Microsoft",
        "BillingAccountId": row["billingProfileId"],
        "SubAccountId": row["subscriptionId"],
        "BillingCurrency": row["billingCurrency"],
        "ChargePeriodStart": start_date,
        "ChargePeriodEnd": start_date + pd.Timedelta(days=1),
        "ServiceName": "Virtual Machines",
        "ServiceCategory": "Compute",
        "ResourceId": row["resourceId"],
        "ChargeCategory": "Usage",
        "BilledCost": cost,
        "EffectiveCost": cost
    }


def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Synthetic AWS CUR test record
    aws_record = {
        "bill/PayerAccountId": "AWS-ACCOUNT-001",
        "lineItem/UsageAccountId": "AWS-SUB-001",
        "lineItem/CurrencyCode": "USD",
        "lineItem/UsageStartDate": "2024-09-01T00:00:00Z",
        "lineItem/UsageEndDate": "2024-09-02T00:00:00Z",
        "lineItem/ProductCode": "AmazonEC2",
        "lineItem/Operation": "RunInstances",
        "lineItem/ResourceId": "i-demo-001",
        "lineItem/LineItemType": "Usage",
        "pricing/term": "OnDemand",
        "lineItem/UnblendedCost": "12.50"
    }

    # Synthetic Azure actual-cost test record
    azure_record = {
        "billingProfileId": "AZURE-ACCOUNT-001",
        "subscriptionId": "AZURE-SUB-001",
        "billingCurrency": "USD",
        "date": "2024-09-01",
        "meterCategory": "Virtual Machines",
        "resourceId": "vm-demo-001",
        "chargeType": "Usage",
        "pricingModel": "OnDemand",
        "costInBillingCurrency": "15.75"
    }

    pd.DataFrame([aws_record]).to_csv(
        OUTPUT_DIR / "mock_aws_cur.csv",
        index=False
    )

    pd.DataFrame([azure_record]).to_csv(
        OUTPUT_DIR / "mock_azure_billing.csv",
        index=False
    )

    aws_normalized = pd.DataFrame([
        normalize_aws(aws_record)
    ])

    azure_normalized = pd.DataFrame([
        normalize_azure(azure_record)
    ])

    # Confirm identical column structure
    assert aws_normalized.columns.equals(
        azure_normalized.columns
    )

    combined = pd.concat(
        [aws_normalized, azure_normalized],
        ignore_index=True
    )

    combined.to_csv(
        OUTPUT_DIR / "normalized_focus_demo.csv",
        index=False
    )

    print("\nNORMALIZATION REPORT")

    print(combined[[
        "ProviderName",
        "ServiceName",
        "ServiceCategory",
        "BilledCost",
        "EffectiveCost"
    ]].to_string(index=False))

    print("\nSchema Match: True")
    print(f"Total Records: {len(combined)}")
    print(f"Total Effective Cost: {combined['EffectiveCost'].sum()}")
    print("\nNormalization demo completed successfully")


if __name__ == "__main__":
    main()