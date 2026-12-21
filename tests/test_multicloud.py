import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from src.analytics_common import validate_billing_snapshot
from src.multi_cloud import run_multicloud, compare_reports


def fixture(provider, start="2024-09-01"):
    dates = pd.date_range(start, periods=30, tz="UTC")
    rows = []
    for i, date in enumerate(dates):
        value = 35 if provider == "Microsoft" else 10
        if i == 15:
            value *= 5
        rows.append(dict(ProviderName=provider, BillingCurrency="USD",
                         BillingPeriodStart=dates[0], BillingPeriodEnd=dates[-1] + pd.Timedelta(days=1),
                         ChargePeriodStart=date, ChargePeriodEnd=date + pd.Timedelta(days=1),
                         ServiceName="Compute", RegionName="East", ChargeCategory="Usage",
                         ResourceId="resource", BilledCost=value, EffectiveCost=value,
                         ListCost=value * 2, ContractedCost=value))
    return validate_billing_snapshot(pd.DataFrame(rows), provider)


class MultiCloudTests(unittest.TestCase):
    def test_full_run(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            result = run_multicloud(aws_telemetry=None, demo_azure=True, output_root=p, loader=fixture)
            k = result["provider_kpis"]
            self.assertEqual(list(k["Provider"]), ["AWS", "Azure"])
            self.assertEqual(list(k["TotalRecords"]), [30, 30])
            self.assertEqual(result["combined_summary"].iloc[0]["TotalRecords"], 60)
            self.assertAlmostEqual(result["combined_summary"].iloc[0]["TotalBilledCost"], 1530)
            self.assertEqual(result["provider_service_cost"]["Provider"].nunique(), 2)
            self.assertEqual(k.loc[k.Provider.eq("Azure"), "UnitEconomicsStatus"].iloc[0], "Synthetic demonstration")
            self.assertTrue((p/"latest.json").exists())

    def test_nonmatching_periods(self):
        def different(name):
            return fixture(name, "2024-09-01" if name == "AWS" else "2024-10-01")
        with tempfile.TemporaryDirectory() as d:
            result = run_multicloud(aws_telemetry=None, output_root=Path(d), loader=different)
            summary = result["combined_summary"].iloc[0]
            self.assertFalse(summary["ComparableBillingPeriods"])
            self.assertTrue(pd.isna(summary["TotalBilledCost"]))

    def test_wrong_provider(self):
        df, periods = fixture("AWS")
        df["BillingPeriodStart"] = periods.iloc[0]["BillingPeriodStart"]
        df["BillingPeriodEnd"] = periods.iloc[0]["BillingPeriodEnd"]
        with self.assertRaises(ValueError):
            validate_billing_snapshot(df, "Microsoft")


if __name__ == "__main__":
    unittest.main()
