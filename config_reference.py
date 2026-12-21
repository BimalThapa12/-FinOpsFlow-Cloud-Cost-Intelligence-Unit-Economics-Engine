"""Reference only. Merge any missing constants into existing src/config.py."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
CLEANED_DATA_DIR = DATA_DIR / "cleaned"
PARQUET_DIR = DATA_DIR / "parquet"
DATABASE_PATH = BASE_DIR / "database" / "finops.duckdb"
DATABASE_DIR = DATABASE_PATH.parent
AWS_TABLE = "aws_focus"
AWS_RAW_PATH = RAW_DATA_DIR / "aws_billing_focus.csv"
AWS_CLEANED_PATH = CLEANED_DATA_DIR / "aws_focus_cleaned.csv"
TELEMETRY_PATH = RAW_DATA_DIR / "application_telemetry_synthetic.csv"
OUTPUT_DIR = BASE_DIR / "outputs"
ANALYTICS_DIR = OUTPUT_DIR / "analytics"
ANOMALY_DIR = OUTPUT_DIR / "anomalies"
UNIT_ECONOMICS_DIR = OUTPUT_DIR / "unit_economics"
OPTIMIZATION_DIR = OUTPUT_DIR / "optimization"
FORECAST_DIR = OUTPUT_DIR / "forecasts"
REPORT_DIR = OUTPUT_DIR / "reports"
WINDOW_SIZE = 7
Z_THRESHOLD = 2.0
MIN_EXCESS_COST = 1.0
COST_SHARE_THRESHOLD = 20
EFFICIENCY_THRESHOLD = 80
HIGH_PRIORITY_EXCESS_COST = 10
FORECAST_DAYS = 7


def initialize_directories():
    for d in (RAW_DATA_DIR, CLEANED_DATA_DIR, PARQUET_DIR, DATABASE_DIR, ANALYTICS_DIR,
              ANOMALY_DIR, UNIT_ECONOMICS_DIR, OPTIMIZATION_DIR, FORECAST_DIR, REPORT_DIR):
        d.mkdir(parents=True, exist_ok=True)
