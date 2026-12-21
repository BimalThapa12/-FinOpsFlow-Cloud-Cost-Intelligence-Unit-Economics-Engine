# FinOpsFlow — complete remaining automation

This add-on replaces the partial analytics module and main runner, and adds anomaly detection, unit economics, optimization, forecasting, dashboard, tests, and a Windows script. It **reuses** the already-working ingestion, cleaning, validation, reconciliation, duplicate detection, storage, export, and reporting modules. It does not include any billing data, database, credentials, or your existing notebooks.

## Install

1. Back up or commit your current project. Close every active notebook kernel that has DuckDB open.
2. Extract the ZIP. Copy the contents of the package into your project root (merge the folders, including `src`; replace only the supplied files). Keep your existing `src/config.py`, `src/database.py`, `src/__init__.py`, and ingestion-related modules intact. **Do not replace your existing database or input files.**
3. Compare `config_reference.py` with `src/config.py`. Add missing definitions only; the configuration reference assumes it is placed inside src if used wholesale. It is not imported by the pipeline.
4. From PowerShell with your virtual environment active:

   ```powershell
   python -m pip install -r requirements_analytics.txt
   python -m unittest discover -s tests -p test_analytics_pipeline.py
   python main.py --analytics-only
   python main.py
   python -m streamlit run dashboard/app.py
   ```

The first analytics-only run tests the new stage without touching the staging store. The full run calls your previous ingestion pipeline, then every analytics stage. `python main.py --ingestion-only` is available to validate staging separately.

## Telemetry

Default: `data/raw/application_telemetry_synthetic.csv`, using BillingDate, APIRequests, ActiveCustomers, Transactions, DataProcessedGB, Revenue. Each UTC billing date needs exactly one row, with nonnegative finite activity metrics. Extra dates outside the approved data are ignored. If a missing date or incompatible schema is reported, correct the telemetry file before rerunning; the engine does not invent records.

For actual telemetry aligned to the approved billing population, date and USD currency:

```powershell
python main.py --analytics-only --telemetry data/raw/application_telemetry.csv --real-telemetry
```

The flag changes the report label; it does not authenticate telemetry. Only use it if the right application actually generated the data.

## Outputs

- outputs/analytics: 11 CSV reports, including overall KPIs, services, daily cost, regions, charges, concentration, credits, discounts, resources, operational costs and service daily usage.
- outputs/anomalies: daily and service-level rolling baselines, anomalies and financial attribution.
- outputs/unit_economics: daily and service metrics, operational KPIs and efficiency scores.
- outputs/optimization: rule-based recommendations with evidence basis.
- outputs/forecasts: 7-day billed usage forecast and 7-day holdout comparison.
- outputs/reports: existing ingestion JSON reports.
- data/parquet: existing ingestion Parquet exports.

## Scheduling (optional)

Use Windows Task Scheduler. Create a daily task with Program/script `powershell.exe` and arguments:

```
-NoProfile -ExecutionPolicy RemoteSigned -File "D:\infotact_finop_Project\-FinOpsFlow-Cloud-Cost-Intelligence-Unit-Economics-Engine\run_pipeline.ps1"
```

Set Start in to the project root. Select "Do not start a new instance" for overlapping runs. Test Run manually; ensure notebooks are closed before scheduling. If the unsigned script is blocked, use `.venv\Scripts\python.exe` directly as Program/script and the absolute path of `main.py` as its argument. A scheduled run does not download new billing files automatically. Dashboard reads CSV files without opening the database.

## Scope and limitations

- Analytics read only approved `aws_focus` (94,351 records in the last confirmed baseline), NOT `aws_focus_staging`. Your 9,441 staged September records remain unmerged. New staged files need separate reconciliation and approval before their cost figures appear in analytics.
- All analytical timestamps use UTC; dates may differ from earlier notebooks that cast timestamps under India-local timezone. All cost reports require AWS USD. This implementation reads the analytical columns into Pandas and is intended for the current dataset size, not massive enterprise exports.
- Anomaly detection compares usage billed cost against the previous seven calendar days. Missing service observations on a present billing day are presumed zero; missing whole days are not silently filled. Attribution is not evidence of a technical root cause.
- Unit economics uses effective usage costs as an operational proxy; credits and other charges remain visible in net financial metrics. Synthetic telemetry makes the unit metrics demonstrations, not actual company results.
- The forecast compares a trailing-seven-day mean and weekly naive model using the last seven historical days as a holdout, then forecasts from the latest approved day. Thirty days of data is insufficient for a reliable production or long-term forecast. No confidence interval is claimed.
- All thresholds are configurable and preliminary. Observed costs in recommendations are not guaranteed savings.
- CSV reports replace prior versions one at a time. Failure stops the process; previously generated files can remain, so run the dashboard after a successful complete run. Do not schedule concurrent writers.
- Ingestion implementation/signatures are based on the earlier code in this conversation. If you changed them, adjust the run_ingestion wrapper in main.py accordingly.

## What was checked before delivery

- Python source compilation passed.
- The included fixture-based unit test passed.
- The analytics functions were exercised directly on the uploaded aws_focus_cleaned.csv (94,351 rows, 50 services, $833.612334 billed and $304.32 effective). They produced 11 cost reports, 4 daily anomaly rows, 18 service anomaly rows, 30 unit-economics rows using newly generated synthetic test telemetry, and a seven-day forecast.
- The original local DuckDB database, ingestion code and Streamlit runtime were not available for a full integration test. The test environment did not have DuckDB installed, and dependency download was blocked. Run the commands above on your PC to verify the actual integration.
