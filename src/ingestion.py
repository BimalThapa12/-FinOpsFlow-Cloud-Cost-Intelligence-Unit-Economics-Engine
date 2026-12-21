import hashlib
import logging
import pandas as pd

from src.config import AWS_RAW_PATH


logger = logging.getLogger(__name__)


REQUIRED_COLUMNS = [
    "BillingPeriodStart",
    "BillingPeriodEnd",
    "ChargePeriodStart",
    "ChargePeriodEnd",
    "ServiceName",
    "ChargeCategory",
    "BillingCurrency",
    "BilledCost",
    "EffectiveCost"
]


def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            sha256.update(chunk)

    return sha256.hexdigest()


def validate_schema(df):

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    logger.info("AWS FOCUS schema validation passed")


def ingest_data():

    if not AWS_RAW_PATH.exists():

        raise FileNotFoundError(
            f"AWS billing file not found: {AWS_RAW_PATH}"
        )

    logger.info(f"Reading: {AWS_RAW_PATH.name}")

    file_hash = calculate_file_hash(AWS_RAW_PATH)

    df = pd.read_csv(
        AWS_RAW_PATH,
        dtype="string",
        low_memory=False
    )

    validate_schema(df)

    logger.info(f"Total records: {len(df):,}")
    logger.info(f"Total columns: {len(df.columns)}")

    return df, file_hash