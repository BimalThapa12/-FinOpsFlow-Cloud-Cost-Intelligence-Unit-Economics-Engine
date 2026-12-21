"""Common helpers for the approved AWS analytical snapshot."""
import logging
import pandas as pd
import numpy as np

from src.config import AWS_TABLE

logger = logging.getLogger(__name__)
REQUIRED = [
    "ProviderName", "BillingCurrency", "ChargePeriodStart", "ChargePeriodEnd",
    "ServiceName", "RegionName", "ChargeCategory", "ResourceId",
    "BilledCost", "EffectiveCost", "ListCost", "ContractedCost"
]
NUMERIC = ["BilledCost", "EffectiveCost", "ListCost", "ContractedCost"]


def prepare_snapshot(df):
    """Validate analytics scope and normalize dates to UTC."""
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError(f"Analytics columns missing: {sorted(missing)}")
    df = df.loc[df["ProviderName"].eq("AWS"), REQUIRED].copy()
    if df.empty:
        raise ValueError("No approved AWS billing records found")
    currencies = df["BillingCurrency"].dropna().unique().tolist()
    if currencies != ["USD"] or df["BillingCurrency"].isna().any():
        raise ValueError(f"This pipeline requires USD-only AWS data; found {currencies}")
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


def load_snapshot():
    from src.database import get_connection
    # Only approved data: never UNION the overlapping staging table.
    with get_connection() as conn:
        conn.execute("SET TimeZone = 'UTC'").fetchall()
        frame = conn.execute(f"SELECT {', '.join(REQUIRED)} FROM {AWS_TABLE}").df()
    return prepare_snapshot(frame)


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
