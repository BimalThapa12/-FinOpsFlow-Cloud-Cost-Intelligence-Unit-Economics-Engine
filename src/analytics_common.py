"""Provider-aware helpers for approved billing snapshots."""
import logging
import pandas as pd
import numpy as np

from src.config import AWS_TABLE
from src import config

PROVIDER_TABLES = {"AWS": AWS_TABLE, "Microsoft": getattr(config, "AZURE_TABLE", "azure_focus")}

logger = logging.getLogger(__name__)
REQUIRED = [
    "ProviderName", "BillingCurrency", "ChargePeriodStart", "ChargePeriodEnd",
    "ServiceName", "RegionName", "ChargeCategory", "ResourceId",
    "BilledCost", "EffectiveCost", "ListCost", "ContractedCost"
]
NUMERIC = ["BilledCost", "EffectiveCost", "ListCost", "ContractedCost"]


def prepare_snapshot(df, provider="AWS"):
    """Validate analytics scope and normalize dates to UTC."""
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError(f"Analytics columns missing: {sorted(missing)}")
    if provider not in PROVIDER_TABLES:
        raise ValueError(f"Unsupported provider: {provider}")
    if not df["ProviderName"].eq(provider).fillna(False).all():
        raise ValueError(f"Unexpected provider in the {provider} approved table")
    df = df.loc[:, REQUIRED].copy()
    if df.empty:
        raise ValueError(f"No approved {provider} billing records found")
    currencies = df["BillingCurrency"].dropna().unique().tolist()
    if currencies != ["USD"] or df["BillingCurrency"].isna().any():
        raise ValueError(f"This pipeline requires USD-only provider data; found {currencies}")
    for col in ["ChargePeriodStart", "ChargePeriodEnd"]:
        df[col] = pd.to_datetime(df[col], utc=True, errors="raise")
        if df[col].isna().any():
            raise ValueError(f"Missing timestamps: {col}")
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="raise")
    for col in ["BilledCost", "EffectiveCost"]:
        if not np.isfinite(df[col].astype(float)).all():
            raise ValueError(f"Non-finite {col} values")
    if df[["ServiceName", "ChargeCategory"]].isna().any().any():
        raise ValueError("Missing service or charge category")
    df["BillingDate"] = df["ChargePeriodStart"].dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize()
    return df


def load_snapshot(provider="AWS"):
    from src.database import get_connection
    table = PROVIDER_TABLES[provider]
    # Only approved data: never read aws_focus_staging.
    with get_connection() as conn:
        conn.execute("SET TimeZone = 'UTC'").fetchall()
        frame = conn.execute(f"SELECT {', '.join(REQUIRED)} FROM {table}").df()
    return prepare_snapshot(frame, provider)


def load_billing_snapshot(provider):
    """Return validated charges and distinct UTC billing period(s)."""
    from src.database import get_connection
    table = PROVIDER_TABLES[provider]
    columns = [*REQUIRED, "BillingPeriodStart", "BillingPeriodEnd"]
    with get_connection() as conn:
        conn.execute("SET TimeZone = 'UTC'").fetchall()
        frame = conn.execute(f"SELECT {', '.join(columns)} FROM {table}").df()
    return validate_billing_snapshot(frame, provider)


def validate_billing_snapshot(frame, provider):
    periods = frame[["BillingPeriodStart", "BillingPeriodEnd"]].copy()
    for name in periods:
        periods[name] = pd.to_datetime(periods[name], utc=True, errors="raise")
    if periods.isna().any().any() or (periods["BillingPeriodEnd"] <= periods["BillingPeriodStart"]).any():
        raise ValueError(f"Invalid billing periods for {provider}")
    periods = periods.drop_duplicates().sort_values(["BillingPeriodStart", "BillingPeriodEnd"]).reset_index(drop=True)
    return prepare_snapshot(frame, provider), periods


def safe_divide(numerator, denominator):
    return numerator / denominator.replace(0, np.nan)


def export_reports(reports, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, frame in reports.items():
        path = directory / f"{name}.csv"
        temp = path.with_suffix(".csv.tmp")
        frame.to_csv(temp, index=False)
        temp.replace(path)
        logger.info("%s: %s rows", path.name, len(frame))
    return reports
