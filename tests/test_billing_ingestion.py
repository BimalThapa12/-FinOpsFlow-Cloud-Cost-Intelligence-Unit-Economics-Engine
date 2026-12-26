import tempfile
import unittest
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from src.billing_ingestion import ingest_billing_source


class BillingIngestionTests(unittest.TestCase):
    def test_chunked_provider_split_and_parquet_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "billing.csv"
            output = root / "parquet"

            base = {
                "BillingCurrency": "USD",
                "BillingPeriodStart": "2024-09-01T00:00:00Z",
                "BillingPeriodEnd": "2024-10-01T00:00:00Z",
                "ChargePeriodStart": "2024-09-01T00:00:00Z",
                "ChargePeriodEnd": "2024-09-02T00:00:00Z",
                "ServiceName": "Compute",
                "ChargeCategory": "Usage",
                "BilledCost": "10.00",
                "EffectiveCost": "9.50",
            }
            pd.DataFrame([
                {"ProviderName": "AWS", **base},
                {"ProviderName": "Microsoft", **base},
                {"ProviderName": "AWS", **base},
            ]).to_csv(source, index=False)

            report = ingest_billing_source(source, output, chunksize=1)

            aws = pq.read_table(output / "aws_billing_focus.parquet")
            azure = pq.read_table(output / "azure_billing_focus.parquet")

            self.assertEqual(aws.num_rows, 2)
            self.assertEqual(azure.num_rows, 1)
            self.assertEqual(report["AWSRecords"], 2)
            self.assertEqual(report["AzureRecords"], 1)
            self.assertTrue((output / "billing_ingestion_report.json").exists())

    def test_missing_required_column_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "billing.csv"
            source.write_text("ProviderName,BilledCost\nAWS,10\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                ingest_billing_source(source, root / "parquet")


if __name__ == "__main__":
    unittest.main()
