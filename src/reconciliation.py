import pandas as pd

from src.database import get_connection
from src.config import AWS_TABLE


def reconcile_data(valid_data):

    with get_connection() as conn:

        # Register incoming data as a temporary view
        conn.register("incoming_data", valid_data)

        # Existing database summary
        existing_summary = conn.execute(f"""
            SELECT
                COUNT(*) AS TotalRecords,
                MIN(ChargePeriodStart) AS StartDate,
                MAX(ChargePeriodEnd) AS EndDate,
                SUM(BilledCost) AS TotalBilledCost,
                SUM(EffectiveCost) AS TotalEffectiveCost
            FROM {AWS_TABLE}
        """).df()

        # Incoming dataset summary
        incoming_summary = conn.execute("""
            SELECT
                COUNT(*) AS TotalRecords,
                MIN(ChargePeriodStart) AS StartDate,
                MAX(ChargePeriodEnd) AS EndDate,
                SUM(BilledCost) AS TotalBilledCost,
                SUM(EffectiveCost) AS TotalEffectiveCost
            FROM incoming_data
        """).df()

        existing_summary.insert(
            0, "Dataset", "Existing DuckDB"
        )

        incoming_summary.insert(
            0, "Dataset", "Incoming CSV"
        )

        comparison = pd.concat(
            [existing_summary, incoming_summary],
            ignore_index=True
        )

        # Compare database and incoming schemas
        existing_schema = conn.execute(f"""
            DESCRIBE {AWS_TABLE}
        """).df()

        existing_columns = set(
            existing_schema["column_name"]
        )

        incoming_columns = set(valid_data.columns)

        schema_report = {
            "ExistingColumns": len(existing_columns),
            "IncomingColumns": len(incoming_columns),
            "CommonColumns": len(
                existing_columns & incoming_columns
            ),
            "NewColumns": sorted(
                incoming_columns - existing_columns
            ),
            "MissingColumns": sorted(
                existing_columns - incoming_columns
            )
        }

        # Compare billing currencies
        currency_report = conn.execute(f"""
            SELECT
                'Existing DuckDB' AS Dataset,
                BillingCurrency,
                COUNT(*) AS TotalRecords
            FROM {AWS_TABLE}
            GROUP BY BillingCurrency

            UNION ALL

            SELECT
                'Incoming CSV' AS Dataset,
                BillingCurrency,
                COUNT(*) AS TotalRecords
            FROM incoming_data
            GROUP BY BillingCurrency
        """).df()

        conn.unregister("incoming_data")

    return comparison, schema_report, currency_report

def compare_billing_periods(valid_data):

    with get_connection() as conn:

        conn.register("incoming_data", valid_data)

        report = conn.execute(f"""
            WITH existing AS (
                SELECT
                    CAST(BillingPeriodStart AS DATE)
                        AS BillingPeriod,
                    COUNT(*) AS ExistingRecords,
                    SUM(BilledCost) AS ExistingCost
                FROM {AWS_TABLE}
                GROUP BY 1
            ),

            incoming AS (
                SELECT
                    CAST(BillingPeriodStart AS DATE)
                        AS BillingPeriod,
                    COUNT(*) AS IncomingRecords,
                    SUM(BilledCost) AS IncomingCost
                FROM incoming_data
                GROUP BY 1
            )

            SELECT
                COALESCE(
                    e.BillingPeriod,
                    i.BillingPeriod
                ) AS BillingPeriod,

                COALESCE(e.ExistingRecords, 0)
                    AS ExistingRecords,

                COALESCE(i.IncomingRecords, 0)
                    AS IncomingRecords,

                ROUND(COALESCE(e.ExistingCost, 0), 4)
                    AS ExistingCost,

                ROUND(COALESCE(i.IncomingCost, 0), 4)
                    AS IncomingCost,

                CASE
                    WHEN e.BillingPeriod IS NULL
                        THEN 'New Period'

                    WHEN i.BillingPeriod IS NULL
                        THEN 'Historical Period'

                    ELSE 'Overlapping Period'

                END AS Status

            FROM existing e

            FULL OUTER JOIN incoming i
                ON e.BillingPeriod = i.BillingPeriod

            ORDER BY BillingPeriod
        """).df()

        conn.unregister("incoming_data")

    return report