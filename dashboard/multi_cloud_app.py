"""Read the completed multi-cloud run, without connecting to DuckDB."""
from pathlib import Path
import json
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent / "outputs" / "multicloud"
st.set_page_config(page_title="FinOpsFlow Multi-Cloud", layout="wide")
st.title("FinOpsFlow: Multi-cloud cost intelligence")
latest = ROOT / "latest.json"
if not latest.exists():
    st.warning("No complete multi-cloud run. Execute python multi_cloud_main.py --demo-azure-telemetry.")
    st.stop()
run = json.loads(latest.read_text(encoding="utf-8"))
base = ROOT / run["relative_path"]
st.caption(f"Published report run: {run['completed_at']} (UTC) · Approved billing data only")


def read(folder, file):
    path = base / folder / f"{file}.csv"
    if not path.exists():
        st.error(f"Missing report: {folder}/{file}.csv. Rerun the multi-cloud pipeline.")
        st.stop()
    return pd.read_csv(path)


def show_table(frame):
    st.dataframe(frame, use_container_width=True, hide_index=True)


def dated(frame):
    frame = frame.copy()
    frame["BillingDate"] = pd.to_datetime(frame["BillingDate"], errors="raise")
    return frame.set_index("BillingDate").sort_index()


def money(value):
    return f"${float(value):,.2f}"


selected = st.sidebar.radio("Cloud provider", ["All providers", "AWS", "Azure"])
kpis = read("comparison", "provider_kpis")
combined = read("comparison", "combined_summary").iloc[0]

if selected == "All providers":
    st.subheader("Provider comparison")
    comparable = str(combined["ComparableBillingPeriods"]).lower() == "true"
    if comparable:
        st.caption(f"Common billing period: {combined.BillingPeriodStart} to {combined.BillingPeriodEnd} (end exclusive), USD")
        a, b, c = st.columns(3)
        a.metric("Combined billing records", f"{int(combined.TotalRecords):,}")
        b.metric("Net billed cost", money(combined.TotalBilledCost))
        c.metric("Net effective cost", money(combined.TotalEffectiveCost))
        st.bar_chart(kpis.set_index("Provider")[["TotalBilledCost", "TotalEffectiveCost"]])
    else:
        st.warning("Billing periods do not match. Combined cost totals and cross-provider cost comparison are disabled.")
    show_table(kpis)
    daily = read("comparison", "provider_daily_cost")
    st.subheader("Provider daily net billed cost")
    daily["BillingDate"] = pd.to_datetime(daily["BillingDate"])
    if comparable:
        st.line_chart(daily.pivot(index="BillingDate", columns="Provider", values="BilledCost"))
    else:
        show_table(daily)
    st.subheader("Service cost by provider")
    svc = read("comparison", "provider_service_cost")
    show_table(svc.sort_values(["Provider", "BilledCost"], ascending=[True, False]))
    st.info("These are different sample workloads, not a like-for-like price benchmark. AWS staged rows are excluded. Select a provider to inspect its anomalies, unit costs and forecasts.")
else:
    folder = selected.lower()
    k = kpis.loc[kpis["Provider"].eq(selected)].iloc[0]
    a, b, c, d = st.columns(4)
    a.metric("Billing records", f"{int(k.TotalRecords):,}")
    b.metric("Net billed cost", money(k.TotalBilledCost))
    c.metric("Net effective cost", money(k.TotalEffectiveCost))
    d.metric("Services", int(k.TotalServices))
    show_table(read(f"{folder}/analytics", "billing_periods"))
    tabs = st.tabs(["Cost analytics", "Anomalies", "Unit economics", "Recommendations", "Forecast"])
    with tabs[0]:
        daily = dated(read(f"{folder}/analytics", "daily_cost"))
        st.subheader("Daily net billed and effective cost")
        st.line_chart(daily[["BilledCost", "EffectiveCost"]])
        left, right = st.columns(2)
        with left:
            st.subheader("Top services by net billed cost")
            st.bar_chart(read(f"{folder}/analytics", "service_cost").head(10).set_index("ServiceName")["BilledCost"])
        with right:
            st.subheader("Top regions by net billed cost")
            st.bar_chart(read(f"{folder}/analytics", "region_cost").head(10).set_index("RegionName")["BilledCost"])
        for label, report in [("Charge categories", "charge_category"), ("Cost concentration", "cost_concentration"),
                              ("Credits", "credit_analysis"), ("Contracted discounts", "discount_analysis"),
                              ("Operational cost", "operational_cost"), ("Top resources", "resource_cost")]:
            st.subheader(label)
            data = read(f"{folder}/analytics", report)
            show_table(data.head(50) if report == "resource_cost" else data)
    with tabs[1]:
        st.caption("Usage billed cost, measured against prior days. Financial attribution is not a confirmed technical root cause.")
        st.line_chart(dated(read(f"{folder}/anomalies", "daily_cost_analysis"))[["DailyCost", "RollingMean"]])
        for label, report in [("Daily anomalies", "daily_anomalies"), ("Service anomalies", "service_anomalies"),
                              ("Cost contributors", "root_cause_analysis")]:
            st.subheader(label)
            show_table(read(f"{folder}/anomalies", report))
    with tabs[2]:
        st.info(str(k.UnitEconomicsStatus))
        if str(k.UnitEconomicsStatus).startswith("Not evaluated"):
            st.caption("Supply independent dated telemetry or rerun with --demo-azure-telemetry for an explicitly synthetic demonstration.")
        else:
            u = read(f"{folder}/unit_economics", "daily_unit_economics")
            st.caption("Cloud cost contribution margin excludes other business expenses. Synthetic metrics are not observed business performance.")
            show_table(read(f"{folder}/unit_economics", "unit_kpis"))
            st.line_chart(dated(u)[["OperationalCostPerTransaction"]])
            st.line_chart(dated(u)[["EfficiencyScore"]])
            show_table(u)
            show_table(read(f"{folder}/unit_economics", "service_unit_economics"))
    with tabs[3]:
        st.caption("Rule-based review items; observed costs are not guaranteed savings.")
        r = read(f"{folder}/optimization", "cost_recommendations")
        priority = st.multiselect("Priority", ["High", "Medium", "Low"], default=["High", "Medium", "Low"])
        show_table(r[r["Priority"].isin(priority)])
        st.download_button("Download recommendations", r.to_csv(index=False), f"{folder}_cost_recommendations.csv", "text/csv")
    with tabs[4]:
        st.info(str(k.ForecastStatus))
        if int(k.ForecastDays) > 0:
            f = read(f"{folder}/forecasts", "cost_forecast")
            st.line_chart(dated(f)[["ForecastUsageBilledCost"]])
            show_table(f)
            show_table(read(f"{folder}/forecasts", "forecast_metrics"))
            st.warning("Historical short-horizon demonstration only. One month does not support a validated long-term forecast; credits are excluded.")
