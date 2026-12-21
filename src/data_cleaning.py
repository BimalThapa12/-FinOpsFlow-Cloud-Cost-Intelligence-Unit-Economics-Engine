import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


DATE_COLUMNS = [
    "BillingPeriodStart",
    "BillingPeriodEnd",
    "ChargePeriodStart",
    "ChargePeriodEnd"
]

NUMERIC_COLUMNS = [
    "BilledCost",
    "EffectiveCost",
    "ListCost",
    "ContractedCost",
    "ConsumedQuantity",
    "PricingQuantity",
    "ListUnitPrice",
    "ContractedUnitPrice"
]


def clean_data(raw_data):

    df = raw_data.copy()

    initial_rows = len(df)

    # Clean column names
    df.columns = df.columns.str.strip()

    # Clean text values
    for column in df.select_dtypes(
        include=["object", "string"]
    ).columns:

        df[column] = df[column].str.strip()

        df[column] = df[column].replace("", pd.NA)

    # Convert date columns
    for column in DATE_COLUMNS:

        if column in df.columns:

            df[column] = pd.to_datetime(
                df[column],
                errors="coerce",
                utc=True
            )

    # Convert numeric columns
    for column in NUMERIC_COLUMNS:

        if column in df.columns:

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

    # Identify exact duplicate records
    duplicate_count = int(df.duplicated().sum())

    # Preserve duplicates until their origin is verified

    logger.info(f"Input records: {initial_rows:,}")
    logger.info(f"Exact duplicates: {duplicate_count:,}")
    logger.info(f"Cleaned records: {len(df):,}")

    return df