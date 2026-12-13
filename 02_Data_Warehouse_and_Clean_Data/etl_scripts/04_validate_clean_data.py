from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = BASE_DIR / "data_cleaned"

orders = pd.read_csv(CLEAN_DIR / "orders_clean.csv", low_memory=False)
complaints = pd.read_csv(CLEAN_DIR / "complaints_clean.csv", low_memory=False)
customers = pd.read_csv(CLEAN_DIR / "master_customers_clean.csv", low_memory=False)
restaurants = pd.read_csv(CLEAN_DIR / "master_restaurants_clean.csv", low_memory=False)
zones = pd.read_csv(CLEAN_DIR / "master_zones_clean.csv", low_memory=False)
riders = pd.read_csv(CLEAN_DIR / "master_riders_clean.csv", low_memory=False)
calendar = pd.read_csv(CLEAN_DIR / "calendar_clean.csv", low_memory=False)

c_dt = pd.to_datetime(complaints["CreatedAt"], errors="coerce")
r_dt = pd.to_datetime(complaints["ResolvedAt"], errors="coerce")

print("=== VALIDATION REPORT ===")
print("Orders rows:", len(orders), "| Unique OrderIDs:", orders["OrderID"].nunique())
print("Orders last column:", orders.columns[-1])
print("Orders Peak value counts:", orders["Peak"].value_counts(dropna=False).to_dict())
print("Orphan CustomerIDs:", (~orders["CustomerID"].isin(customers["CustomerID"])).sum())
print("Orphan RestaurantIDs:", (~orders["RestaurantID"].isin(restaurants["RestaurantID"])).sum())
print("Orphan ZoneIDs:", (~orders["ZoneID"].isin(zones["ZoneID"])).sum())
print("Orphan RiderIDs (non-null):", (~orders["RiderID"].dropna().isin(riders["RiderID"])).sum())
print("Negative amounts in orders:", ((orders["Subtotal"] < 0) | (orders["DeliveryFee"] < 0) | (orders["Discount"] < 0)).sum())
print("\nComplaints rows:", len(complaints), "| Unique OrderIDs:", complaints["OrderID"].nunique())
print("ResolvedAt < CreatedAt count:", (r_dt < c_dt).sum())
print("Complaints categories:\n", complaints["Category"].value_counts(dropna=False))
print("\nCustomers rows:", len(customers), "| Reordered60d == 1:", (customers["Reordered60d"] == 1).sum())
print("Customers Reordered60d values:", customers["Reordered60d"].value_counts(dropna=False).to_dict())
print("Calendar rows:", len(calendar))