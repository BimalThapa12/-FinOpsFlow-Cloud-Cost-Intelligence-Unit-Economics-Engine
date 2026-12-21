import duckdb

from src.config import RAW_DATA_DIR

FILE_PATH = RAW_DATA_DIR / "aws_new_data.csv"

with duckdb.connect(":memory:") as conn:

    conn.read_csv(
        str(FILE_PATH),
        all_varchar=True
    ).create_view("aws_data")

    print("\nTOTAL RECORDS")
    print(conn.execute("""
        SELECT COUNT(*) AS TotalRecords
        FROM aws_data
    """).df())

    print("\nPROVIDERS")
    print(conn.execute("""
        SELECT ProviderName, COUNT(*) AS Records
        FROM aws_data
        GROUP BY ProviderName
    """).df())

    print("\nBILLING PERIODS")
    print(conn.execute("""
        SELECT BillingPeriodStart, COUNT(*) AS Records
        FROM aws_data
        GROUP BY BillingPeriodStart
        ORDER BY BillingPeriodStart
    """).df())

    print("\nDATE RANGE")
    print(conn.execute("""
        SELECT
            MIN(CAST(ChargePeriodStart AS TIMESTAMPTZ)) AS StartDate,
            MAX(CAST(ChargePeriodEnd AS TIMESTAMPTZ)) AS EndDate
        FROM aws_data
    """).df())

    print("\nCOST SUMMARY")
    print(conn.execute("""
        SELECT
            BillingCurrency,
            SUM(CAST(BilledCost AS DOUBLE)) AS TotalBilledCost,
            SUM(CAST(EffectiveCost AS DOUBLE)) AS TotalEffectiveCost
        FROM aws_data
        GROUP BY BillingCurrency
    """).df())

    print("\nCOLUMN NAMES")
    print(conn.execute("""
        DESCRIBE aws_data
    """).df())