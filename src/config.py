from pathlib import Path

# Project root
BASE_DIR = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
CLEANED_DATA_DIR = DATA_DIR / "cleaned"

# Database
DATABASE_DIR = BASE_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "finops.duckdb"
AWS_TABLE = "aws_focus"

# Input files
AWS_RAW_PATH = RAW_DATA_DIR / "aws_billing_focus.csv"
AWS_CLEANED_PATH = CLEANED_DATA_DIR / "aws_focus_cleaned.csv"
TELEMETRY_PATH = RAW_DATA_DIR / "application_telemetry_synthetic.csv"

# Output directories
OUTPUT_DIR = BASE_DIR / "outputs"

ANALYTICS_DIR = OUTPUT_DIR / "analytics"
ANOMALY_DIR = OUTPUT_DIR / "anomalies"
UNIT_ECONOMICS_DIR = OUTPUT_DIR / "unit_economics"
OPTIMIZATION_DIR = OUTPUT_DIR / "optimization"
FORECAST_DIR = OUTPUT_DIR / "forecasts"

# Anomaly detection
WINDOW_SIZE = 7
Z_THRESHOLD = 2.0
MIN_EXCESS_COST = 1.0

# Cost optimization
COST_SHARE_THRESHOLD = 20
EFFICIENCY_THRESHOLD = 80
HIGH_PRIORITY_EXCESS_COST = 10

# Forecasting
FORECAST_DAYS = 7


def initialize_directories():
    directories = [
        RAW_DATA_DIR,
        CLEANED_DATA_DIR,
        DATABASE_DIR,
        ANALYTICS_DIR,
        ANOMALY_DIR,
        UNIT_ECONOMICS_DIR,
        OPTIMIZATION_DIR,
        FORECAST_DIR
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        

PARQUET_DIR = DATA_DIR / "parquet"

REPORT_DIR = OUTPUT_DIR / "reports"

AZURE_RAW_PATH = RAW_DATA_DIR / "azure_billing_focus.csv"

AZURE_CLEANED_PATH = (
    CLEANED_DATA_DIR / "azure_focus_cleaned.csv"
)

AZURE_TABLE = "azure_focus"