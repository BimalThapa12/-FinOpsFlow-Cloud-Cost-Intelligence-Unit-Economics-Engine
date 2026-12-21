"""Basic and advanced cost reports."""
import pandas as pd
from src.config import ANALYTICS_DIR
from src.analytics_common import load_snapshot, safe_divide, export_reports


def generate_cost_analytics(df=None, output_dir=None, provider="AWS"):
    if df is None:
        df = load_snapshot(provider)
    usage = df[df["ChargeCategory"].eq("Usage")]
    credits = df[df["ChargeCategory"].eq("Credit")]

    kpis = pd.DataFrame([{
        "BillingCurrency": "USD",
        "TotalRecords": len(df),
        "TotalServices": df["ServiceName"].nunique(),
        "TotalResources": df.loc[df["ResourceId"].fillna("").ne(""), "ResourceId"].nunique(),
        "TotalBilledCost": df["BilledCost"].sum(),
        "TotalEffectiveCost": df["EffectiveCost"].sum(),
        "StartDate": df["ChargePeriodStart"].min(),
        "EndDate": df["ChargePeriodEnd"].max()
    }])

    def grouped(data, key):
        return (data.groupby(key, dropna=False)
                .agg(TotalRecords=("BilledCost", "size"),
                     BilledCost=("BilledCost", "sum"),
                     EffectiveCost=("EffectiveCost", "sum"))
                .reset_index())

    service = grouped(df, "ServiceName").sort_values("BilledCost", ascending=False)
    daily = grouped(df, "BillingDate").sort_values("BillingDate")
    region = grouped(df.assign(RegionName=df["RegionName"].fillna("Unknown")), "RegionName")
    region = region.sort_values("BilledCost", ascending=False)
    category = grouped(df, "ChargeCategory").sort_values("BilledCost", ascending=False)

    concentration = (usage.groupby("ServiceName")["EffectiveCost"].sum()
                     .rename("UsageCost").reset_index()
                     .sort_values(["UsageCost", "ServiceName"], ascending=[False, True]))
    total = concentration["UsageCost"].sum()
    concentration["CostSharePercentage"] = concentration["UsageCost"] / total * 100 if total > 0 else float("nan")
    concentration["CumulativePercentage"] = concentration["CostSharePercentage"].cumsum()

    credit = grouped(credits, "ServiceName").rename(columns={
        "TotalRecords": "CreditRecords", "BilledCost": "BilledCredit", "EffectiveCost": "EffectiveCredit"
    }).sort_values("BilledCredit")
    discount = (usage.dropna(subset=["ListCost", "ContractedCost"]).groupby("ServiceName")
                .agg(TotalListCost=("ListCost", "sum"),
                     TotalContractedCost=("ContractedCost", "sum")).reset_index())
    discount["ContractedDiscount"] = discount["TotalListCost"] - discount["TotalContractedCost"]
    discount["DiscountPercentage"] = safe_divide(discount["ContractedDiscount"], discount["TotalListCost"]) * 100
    discount = discount.sort_values("ContractedDiscount", ascending=False)

    resources = grouped(df[df["ResourceId"].notna() & df["ResourceId"].astype("string").str.strip().ne("")],
                        ["ResourceId", "ServiceName"]).sort_values("EffectiveCost", ascending=False)

    breakdown = daily[["BillingDate", "BilledCost", "EffectiveCost"]].rename(columns={
        "BilledCost": "NetBilledCost", "EffectiveCost": "NetEffectiveCost"
    }).set_index("BillingDate")
    for label, part in [("Usage", usage), ("Credit", credits)]:
        for col in ["BilledCost", "EffectiveCost"]:
            breakdown[label + col] = part.groupby("BillingDate")[col].sum().reindex(breakdown.index, fill_value=0)
    breakdown["OtherEffectiveCost"] = (breakdown["NetEffectiveCost"]
                                       - breakdown["UsageEffectiveCost"] - breakdown["CreditEffectiveCost"])
    breakdown = breakdown.reset_index()
    service_daily = grouped(usage, ["BillingDate", "ServiceName"])
    return export_reports({
        "cost_kpis": kpis, "service_cost": service, "daily_cost": daily,
        "region_cost": region, "charge_category": category, "cost_concentration": concentration,
        "credit_analysis": credit, "discount_analysis": discount, "resource_cost": resources,
        "operational_cost": breakdown, "daily_service_usage": service_daily
    }, ANALYTICS_DIR if output_dir is None else output_dir)
