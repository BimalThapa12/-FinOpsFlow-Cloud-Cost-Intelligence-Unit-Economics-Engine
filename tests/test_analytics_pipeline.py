"""Run from project root: python -m unittest discover -s tests -p test_analytics_pipeline.py"""
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch
import pandas as pd
import numpy as np
from src.analytics_common import prepare_snapshot
from src import cost_analytics, anomaly_detection, unit_economics, cost_optimization, forecasting


class AnalyticsTest(unittest.TestCase):
    def test_pipeline(self):
        dates = pd.date_range("2024-09-01", periods=30, freq="D", tz="UTC")
        rows = []
        for i, day in enumerate(dates):
            for service in ["EC2", "S3"]:
                cost = 100.0 if i == 15 and service == "EC2" else 10.0
                rows.append(dict(ProviderName="AWS", BillingCurrency="USD", ChargePeriodStart=day,
                                 ChargePeriodEnd=day + pd.Timedelta(days=1), ServiceName=service,
                                 RegionName="US East", ChargeCategory="Usage", ResourceId=service,
                                 BilledCost=cost, EffectiveCost=cost, ListCost=cost*2, ContractedCost=cost))
        rows.append({**rows[0], "ChargeCategory":"Credit", "BilledCost":-5, "EffectiveCost":-5})
        frame = prepare_snapshot(pd.DataFrame(rows))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            t = path / "telemetry.csv"
            pd.DataFrame({"BillingDate": dates, "APIRequests":1000, "ActiveCustomers":100,
                          "Transactions":50, "DataProcessedGB":10, "Revenue":200}).to_csv(t, index=False)
            with patch.object(cost_analytics, "ANALYTICS_DIR", path), patch.object(anomaly_detection, "ANOMALY_DIR", path), patch.object(unit_economics, "UNIT_ECONOMICS_DIR", path), patch.object(cost_optimization, "OPTIMIZATION_DIR", path), patch.object(forecasting, "FORECAST_DIR", path):
                a = cost_analytics.generate_cost_analytics(frame)
                b = anomaly_detection.detect_anomalies(a)
                u = unit_economics.calculate_unit_economics(a, t)
                r = cost_optimization.generate_recommendations(a, b, u)
                f = forecasting.forecast_costs(a)
                self.assertEqual(a["cost_kpis"].iloc[0].TotalRecords, 61)
                self.assertAlmostEqual(a["cost_kpis"].iloc[0].TotalBilledCost, 685)
                self.assertTrue(b["daily_anomalies"]["BillingDate"].eq(pd.Timestamp("2024-09-16")).any())
                self.assertTrue(b["service_anomalies"]["ServiceName"].eq("EC2").any())
                self.assertAlmostEqual(u["daily_unit_economics"].iloc[0].OperationalCostPerTransaction, 0.4)
                self.assertTrue(len(r["cost_recommendations"]) > 0)
                self.assertEqual(len(f["cost_forecast"]), forecasting.FORECAST_DAYS)
                self.assertTrue(f["cost_forecast"]["BillingDate"].min() > pd.Timestamp("2024-09-30"))

if __name__ == "__main__":
    unittest.main()
