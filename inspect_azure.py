import pandas as pd
from src.config import RAW_DATA_DIR

df = pd.read_csv(
    RAW_DATA_DIR / "azure_billing_focus.csv",
    low_memory=False
)

print("\nDATASET SHAPE")
print(df.shape)

print("\nPROVIDERS")
print(df["ProviderName"].value_counts())

print("\nBILLING CURRENCY")
print(df["BillingCurrency"].value_counts())

print("\nBILLING PERIODS")
print(df["BillingPeriodStart"].value_counts())

print("\nTOTAL SERVICES")
print(df["ServiceName"].nunique())

print("\nDUPLICATE RECORDS")
print(df.duplicated().sum())

print("\nMISSING VALUES")
print(df.isnull().sum().to_string())

print("\nCOST SUMMARY")
print(
    df.groupby("BillingCurrency")[
        ["BilledCost", "EffectiveCost"]
    ].sum()
)

print("\nCOLUMN NAMES")
print(df.columns.tolist())