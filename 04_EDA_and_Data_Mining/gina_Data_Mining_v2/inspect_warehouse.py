from pathlib import Path
import sqlite3
import pandas as pd

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 1000)
pd.set_option("display.max_colwidth", 80)

# البحث عن قاعدة البيانات تلقائياً
candidates = [
    Path("warehouse.db"),
    Path("gina_Data_Mining") / "warehouse.db",
]
db_path = next((p for p in candidates if p.exists()), None)

if not db_path:
    raise FileNotFoundError("لم يتم العثور على warehouse.db في المسار الحالي أو gina_Data_Mining.")

print(f"Using DB: {db_path.resolve()}\n")
conn = sqlite3.connect(db_path)

tables_to_check = [
    "FactOrders",
    "FactComplaints",
    "DimRestaurant",
    "DimZone",
    "DimPromo",
    "DimCalendar",
    "DimCity",
    "DimCustomer",
    "DimRider",
]

for tbl in tables_to_check:
    print("=" * 70)
    print(f"TABLE: {tbl}")
    print("=" * 70)
    try:
        count = pd.read_sql(f'SELECT COUNT(*) AS cnt FROM "{tbl}";', conn)["cnt"].iloc[0]
        print(f"Total rows: {count:,}")

        df = pd.read_sql(f'SELECT * FROM "{tbl}" LIMIT 5;', conn)
        print("Columns:", list(df.columns))
        print("\nSample rows:")
        print(df.head(3))

        # عرض قيم مميزة للأعمدة الفئوية / النصية القصيرة لمساعدتنا في الـ Mining
        full_sample = pd.read_sql(f'SELECT * FROM "{tbl}" LIMIT 20000;', conn)
        print("\nLow-cardinality / categorical columns (<= 25 unique values):")
        found_cat = False
        for col in full_sample.columns:
            nunique = full_sample[col].nunique(dropna=True)
            if 1 <= nunique <= 25:
                found_cat = True
                vc = full_sample[col].value_counts(dropna=False).head(10).to_dict()
                print(f"  - {col} ({nunique} unique): {vc}")
        if not found_cat:
            print("  (None with <= 25 unique values in sample)")
    except Exception as e:
        print(f"Error reading {tbl}: {e}")
    print()

conn.close()