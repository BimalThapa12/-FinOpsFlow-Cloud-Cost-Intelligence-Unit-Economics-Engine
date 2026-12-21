import logging
import numpy as np

logger = logging.getLogger(__name__)


def validate_data(df):

    missing_cost = (
        df["BilledCost"].isna() |
        df["EffectiveCost"].isna()
    )

    invalid_cost = (
        ~np.isfinite(df["BilledCost"].astype(float)) |
        ~np.isfinite(df["EffectiveCost"].astype(float))
    )

    missing_dates = (
        df["ChargePeriodStart"].isna() |
        df["ChargePeriodEnd"].isna() |
        df["BillingPeriodStart"].isna() |
        df["BillingPeriodEnd"].isna()
    )

    invalid_dates = (
        (df["ChargePeriodStart"] >= df["ChargePeriodEnd"]) |
        (df["BillingPeriodStart"] >= df["BillingPeriodEnd"])
    )

    missing_currency = df["BillingCurrency"].isna()

    missing_category = df["ChargeCategory"].isna()

    invalid_mask = (
        missing_cost |
        invalid_cost |
        missing_dates |
        invalid_dates |
        missing_currency |
        missing_category
    )

    valid_data = df.loc[~invalid_mask].copy()
    rejected_data = df.loc[invalid_mask].copy()

    report = {
        "TotalRecords": len(df),
        "ValidRecords": len(valid_data),
        "RejectedRecords": len(rejected_data),
        "MissingCost": int(missing_cost.sum()),
        "InvalidCost": int(invalid_cost.sum()),
        "MissingDates": int(missing_dates.sum()),
        "InvalidDates": int(invalid_dates.sum()),
        "MissingCurrency": int(missing_currency.sum()),
        "MissingCategory": int(missing_category.sum()),
        "ExactDuplicates": int(df.duplicated().sum()),
        "NegativeBilledCost": int(
            (df["BilledCost"] < 0).sum()
        ),
        "NegativeEffectiveCost": int(
            (df["EffectiveCost"] < 0).sum()
        )
    }

    logger.info(
        f"Valid records: {len(valid_data):,}"
    )

    logger.info(
        f"Rejected records: {len(rejected_data):,}"
    )

    return valid_data, rejected_data, report