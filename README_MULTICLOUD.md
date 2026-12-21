# FinOpsFlow multi-cloud extension

This extension reuses the existing AWS analytics functions for AWS and Microsoft Azure, preserves the original AWS runner and dashboard, and provides a new multi-cloud runner and dashboard. It assumes the prior Azure ingestion step created an approved `azure_focus` table and the original AWS table remains `aws_focus`. It does not include or modify billing data.

## Install

1. Commit or back up your current project first. Close Jupyter kernels holding DuckDB connections.
2. Extract the ZIP and merge its contents into your existing project root. Replace the six supplied shared analytics module files in `src` with the newer, backward-compatible versions. Do **not** overwrite or delete the existing config, database, AWS/Azure ingestion files, original main.py or dashboard/app.py. The ZIP does not contain them.
3. Your existing configuration needs AWS_TABLE, AZURE_TABLE (default azure_focus), TELEMETRY_PATH, OUTPUT_DIR and the previous analytics directories and thresholds. Retain them.
4. If dependencies are not yet installed:

   ```powershell
   python -m pip install duckdb pandas numpy streamlit
   ```

## Execute

From the project root with the Python environment activated:

```powershell
python -m unittest discover -s tests -p test_multicloud.py
python multi_cloud_main.py --demo-azure-telemetry
python -m streamlit run dashboard/multi_cloud_app.py
```

The --demo-azure-telemetry option builds a separate, reproducible synthetic Azure application activity file for that run. It does not reuse or modify AWS telemetry or claim measured Azure performance. If you do not want synthetic Azure business metrics, omit the option; Azure cost, anomaly, optimization and forecast reports still run, while Azure unit economics is clearly marked not evaluated.

For separately verified Azure application telemetry with matching UTC dates, application scope, costs and USD revenue:

```powershell
python multi_cloud_main.py --azure-telemetry data/raw/azure_application_telemetry.csv --azure-real-telemetry
```

The telemetry requires one row per billing date and columns BillingDate, APIRequests, ActiveCustomers, Transactions, DataProcessedGB, Revenue. The flag only changes the label; it does not authenticate telemetry or establish comparable workloads.

To execute the existing ingestion functions before both analytics stages (requires original main.py's run_ingestion() and src/azure_ingestion.py's ingest_azure_data()):

```powershell
python multi_cloud_main.py --refresh-ingestion --demo-azure-telemetry
```

By default the new runner is read-only with respect to DuckDB. The existing ingestion safety policies remain in effect; newly staged or irreconcilable files are not automatically promoted.

## Scope and expected results

Based on the user's reported approved AWS snapshot (94,351 rows) and extracted Azure snapshot (270,492 rows), if both approved tables contain those totals and their exact UTC billing period start AND end match:
- AWS net billed: $833.61; net effective: $304.32.
- Azure net billed: $70,846.09; net effective: $72,006.16.
- Combined rows: 364,843; combined net billed: $71,679.70; combined net effective: $72,310.48.

These are different sample workloads, not a provider price benchmark. The engine only produces combined totals if the two tables share one identical billing period and currency. It preserves provider identity in service and regional breakdowns. AWS staging records are excluded. All costs remain USD; no FX conversion.

Reports are written to outputs/multicloud/runs/<UTC-run-id>/aws and /azure, with cross-provider reports in /comparison. The latest.json pointer advances only after both providers finish mandatory analytics, preventing the dashboard from reading mixed or partially generated runs. Older runs remain for audit; remove them manually if disk space becomes an issue. Existing AWS outputs and app remain unchanged.

Statistical anomaly detection and cost forecasts are separate within each provider. Forecasting requires at least 14 consecutive historical days and can be explicitly unavailable; the seven-day forecast is a historical demonstration with no uncertainty guarantee. Recommendations are rule-based review actions, not guaranteed savings.

Unit economics is provider-specific: Azure has no verified real telemetry by default. Using independent synthetic activity illustrates functionality only, not relative cloud efficiency. No combined business unit costs or margins are calculated.

## Verification

Source compilation, three multi-cloud fixture tests (matching periods, mismatched periods, and provider mismatch), and the previous analytics regression test passed in the development environment. Actual uploaded AWS data was also checked for records, billed cost and anomaly results. The actual Azure file/database and installed Streamlit runtime were not available to the extension author, so the live provider-specific figures and dashboard require verification on your PC. The sample fixtures are test-only; no billing data is packaged.
