from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data_raw" / "Student Data"

# 1. Inspect Complaints
complaints_path = RAW_DIR / "Complaints (CRM Export).xlsx"
df_comp = pd.read_excel(complaints_path, sheet_name="Complaints")

print("=== 1. COMPLAINTS INSPECTION ===")
print("Completely empty rows:", df_comp.isna().all(axis=1).sum())
print("Exact duplicate rows:", df_comp.duplicated().sum())
print("\nUnique Categories (20):")
print(df_comp["Category"].value_counts(dropna=False))

print("\nSample non-numeric RefundEGP:")
non_num_refund = df_comp[pd.to_numeric(df_comp["RefundEGP"], errors="coerce").isna()]["RefundEGP"].dropna().unique()
print(non_num_refund[:25])

# 2. Inspect Orders Nulls Logic
orders_dir = RAW_DIR / "Order Exports"
order_files = sorted(orders_dir.glob("*.csv"))

delivered_missing_rider = 0
cancelled_with_rider = 0
total_orders = 0

for f in order_files:
    df_ord = pd.read_csv(f)
    total_orders += len(df_ord)
    delivered_missing_rider += len(df_ord[(df_ord["Status"] == "Delivered") & (df_ord["RiderID"].isna() | df_ord["DeliveryMinutes"].isna())])
    cancelled_with_rider += len(df_ord[(df_ord["Status"] == "Cancelled") & (df_ord["RiderID"].notna() | df_ord["DeliveryMinutes"].notna())])

print("\n=== 2. ORDERS LOGIC CHECK ===")
print(f"Total Orders across 36 files: {total_orders}")
print(f"Delivered orders missing Rider/Minutes: {delivered_missing_rider}")
print(f"Cancelled orders having Rider/Minutes: {cancelled_with_rider}")