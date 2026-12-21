import pandas as pd

from src.database import get_connection
from src.config import AWS_TABLE


def detect_duplicates(valid_data):

    with get_connection() as conn:

        conn.register("incoming_data", valid_data)

        # Compare selected billing fields
        query = f"""
            SELECT
                i.*,

                EXISTS (
                    SELECT 1
                    FROM {AWS_TABLE} AS e
                    WHERE
                        CAST(e.ChargePeriodStart AS TIMESTAMPTZ)
                            IS NOT DISTINCT FROM i.ChargePeriodStart

                        AND CAST(e.ChargePeriodEnd AS TIMESTAMPTZ)
                            IS NOT DISTINCT FROM i.ChargePeriodEnd

                        AND e.ServiceName
                            IS NOT DISTINCT FROM i.ServiceName

                        AND e.ChargeCategory
                            IS NOT DISTINCT FROM i.ChargeCategory

                        AND e.BillingCurrency
                            IS NOT DISTINCT FROM i.BillingCurrency

                        AND e.ResourceId
                            IS NOT DISTINCT FROM i.ResourceId

                        AND ROUND(CAST(e.BilledCost AS DOUBLE), 8)
                            IS NOT DISTINCT FROM
                            ROUND(CAST(i.BilledCost AS DOUBLE), 8)

                        AND ROUND(CAST(e.EffectiveCost AS DOUBLE), 8)
                            IS NOT DISTINCT FROM
                            ROUND(CAST(i.EffectiveCost AS DOUBLE), 8)
                ) AS PotentialDuplicate

            FROM incoming_data AS i
        """

        result = conn.execute(query).df()

        conn.unregister("incoming_data")

    duplicate_records = result[
        result["PotentialDuplicate"]
    ].copy()

    new_records = result[
        ~result["PotentialDuplicate"]
    ].copy()

    report = {
        "IncomingRecords": len(result),
        "PotentialDuplicates": len(duplicate_records),
        "UnmatchedRecords": len(new_records),
        "OverlapPercentage": round(
            len(duplicate_records) / len(result) * 100, 2
        ) if len(result) else 0
    }

    return duplicate_records, new_records, report