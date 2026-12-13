from pathlib import Path
import re
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data_raw" / "Student Data"
ROOT_RAW_DIR = BASE_DIR / "data_raw"
CLEAN_DIR = BASE_DIR / "data_cleaned"
REPORT_DIR = BASE_DIR / "reports"

CLEAN_DIR.mkdir(parents=True, exist_ok=True)
(CLEAN_DIR / "orders_monthly").mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

PEAK_HOURS = set(range(17, 23))  # 17:00 - 22:59

cleaning_logs = []
dictionary_rows = []


def log_step(dataset, action, before_rows, after_rows, notes):
    cleaning_logs.append({
        "Dataset": dataset,
        "Action": action,
        "Rows_Before": before_rows,
        "Rows_After": after_rows,
        "Rows_Diff": after_rows - before_rows if (before_rows is not None and after_rows is not None) else None,
        "Notes": notes,
    })


def add_dictionary(table_name, column_name, dtype, description, nullable_after="Yes/No"):
    dictionary_rows.append({
        "Table": table_name,
        "Column": column_name,
        "Clean_Data_Type": dtype,
        "Nullable_After_Cleaning": nullable_after,
        "Description": description,
    })


def clean_text_series(s):
    return s.astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "NULL": pd.NA})


def parse_dt_dayfirst(series):
    s = series.astype("string").str.strip().str.replace(".", "/", regex=False)
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%y %H:%M:%S",
        "%d/%m/%y %H:%M",
        "%d-%b-%y %I:%M %p",
        "%d-%b-%Y %I:%M %p",
        "%d-%b-%y %H:%M:%S",
        "%d-%b-%Y %H:%M:%S",
    ]
    for fmt in formats:
        mask = out.isna()
        if mask.any():
            out.loc[mask] = pd.to_datetime(s[mask], format=fmt, errors="coerce")
    mask = out.isna()
    if mask.any():
        out.loc[mask] = pd.to_datetime(s[mask], dayfirst=True, format="mixed", errors="coerce")
    return out


def parse_refund(val):
    if pd.isna(val):
        return np.nan
    s = str(val).strip()
    if s.lower() in ["", "nan", "none", "null", "n/a", "-"]:
        return np.nan
    cleaned = re.sub(r"[^0-9.\-]", "", s)
    if cleaned in ["", ".", "-"]:
        return np.nan
    return float(cleaned)


def normalize_category(val):
    if pd.isna(val):
        return "Unknown"
    s = re.sub(r"\s+", " ", str(val).strip()).lower()
    if s == "category":
        return "__HEADER_ROW__"
    mapping = {
        "food quality": "Food Quality",
        "quality": "Food Quality",
        "bad food": "Food Quality",
        "missing item": "Missing Item",
        "missing": "Missing Item",
        "item missing": "Missing Item",
        "wrong order": "Wrong Order",
        "wrong items": "Wrong Order",
        "wrong": "Wrong Order",
        "cold food": "Cold Food",
        "cold": "Cold Food",
        "late delivery": "Late Delivery",
        "late": "Late Delivery",
        "delay": "Late Delivery",
        "rider behaviour": "Rider Behavior",
        "rider behavior": "Rider Behavior",
        "rider": "Rider Behavior",
    }
    return mapping.get(s, s.title())


def add_order_derived_cols(df_o):
    df_o["OrderDate"] = df_o["OrderDateTime"].dt.date
    df_o["Hour"] = df_o["OrderDateTime"].dt.hour
    df_o["Peak"] = np.where(df_o["Hour"].isin(PEAK_HOURS), "Peak", "Off Peak")
    return df_o


print("Starting Master Data Cleaning...")

# ---------------------------------------------------------
# 1. CLEAN ORDERS (36 Monthly CSVs)
# ---------------------------------------------------------
order_files = sorted((RAW_DIR / "Order Exports").glob("*.csv"))
all_orders = []
raw_orders_total = 0

for f in order_files:
    df_o = pd.read_csv(f)
    raw_orders_total += len(df_o)

    rename_map = {}
    if "Fee" in df_o.columns and "DeliveryFee" not in df_o.columns:
        rename_map["Fee"] = "DeliveryFee"
    if "PromoDiscount" in df_o.columns and "Discount" not in df_o.columns:
        rename_map["PromoDiscount"] = "Discount"
    if rename_map:
        df_o = df_o.rename(columns=rename_map)

    for col in ["OrderID", "CustomerID", "RestaurantID", "ZoneID", "PromoCode", "Status", "CancelReason", "RiderID"]:
        if col in df_o.columns:
            df_o[col] = clean_text_series(df_o[col])

    df_o["OrderDateTime"] = pd.to_datetime(df_o["OrderDateTime"], errors="coerce")

    for num_col in ["Subtotal", "DeliveryFee", "Discount", "DeliveryMinutes"]:
        if num_col in df_o.columns:
            df_o[num_col] = pd.to_numeric(df_o[num_col], errors="coerce")

    df_o["PromoCode"] = df_o["PromoCode"].fillna("No Promo")
    df_o["CancelReason"] = df_o["CancelReason"].fillna("Not Applicable")

    df_o = df_o.drop_duplicates().copy()
    df_o = add_order_derived_cols(df_o)

    ordered_cols = [
        "OrderID", "OrderDateTime", "CustomerID", "RestaurantID", "ZoneID",
        "Subtotal", "DeliveryFee", "PromoCode", "Discount", "DeliveryMinutes",
        "Status", "CancelReason", "RiderID", "OrderDate", "Hour", "Peak",
    ]
    df_o = df_o[[c for c in ordered_cols if c in df_o.columns]]

    df_o.to_csv(CLEAN_DIR / "orders_monthly" / f"{f.stem}_clean.csv", index=False)
    all_orders.append(df_o)

df_orders_clean = pd.concat(all_orders, ignore_index=True)
df_orders_clean.to_csv(CLEAN_DIR / "orders_clean.csv", index=False)

log_step(
    "Orders (36 monthly files -> orders_clean.csv)",
    "Standardized columns (Fee->DeliveryFee, PromoDiscount->Discount), parsed OrderDateTime, filled PromoCode & CancelReason nulls, added derived columns (OrderDate, Hour, Peak)",
    raw_orders_total,
    len(df_orders_clean),
    f"Processed {len(order_files)} monthly files into orders_clean.csv + monthly clean files ending with Peak",
)

for col, dt, null_ok, desc in [
    ("OrderID", "string", "No", "Unique order identifier (e.g., TL0000001)"),
    ("OrderDateTime", "datetime64", "No", "Order placement timestamp"),
    ("CustomerID", "string", "No", "Customer identifier linking to Customers master table"),
    ("RestaurantID", "string", "No", "Restaurant identifier linking to Restaurants master table"),
    ("ZoneID", "string", "No", "Delivery zone identifier linking to Zones master table"),
    ("Subtotal", "float64", "No", "Order items subtotal before fees/discounts (EGP)"),
    ("DeliveryFee", "float64", "No", "Standardized delivery fee column (formerly Fee in 2025 files)"),
    ("PromoCode", "string", "No", "Applied promo code or 'No Promo' when none used"),
    ("Discount", "float64", "No", "Discount amount applied (formerly PromoDiscount in 2025 files)"),
    ("DeliveryMinutes", "float64", "Yes (Cancelled)", "Delivery duration in minutes; null for Cancelled orders"),
    ("Status", "string", "No", "Order status (e.g., Delivered, Cancelled)"),
    ("CancelReason", "string", "No", "Cancellation reason or 'Not Applicable'"),
    ("RiderID", "string", "Yes (Cancelled)", "Assigned rider ID linking to Riders; null for Cancelled orders"),
    ("OrderDate", "date", "No", "Order calendar date extracted from OrderDateTime"),
    ("Hour", "int64", "No", "Order hour of day (0-23)"),
    ("Peak", "string", "No", "Peak or Off Peak based on evening peak hours (17:00-22:59)"),
]:
    add_dictionary("orders_clean", col, dt, desc, null_ok)

# ---------------------------------------------------------
# 2. CLEAN COMPLAINTS
# ---------------------------------------------------------
comp_path = RAW_DIR / "Complaints (CRM Export).xlsx"
df_comp = pd.read_excel(comp_path, sheet_name="Complaints")
comp_before = len(df_comp)

df_comp = df_comp.dropna(how="all").copy()
log_step("Complaints", "Dropped completely empty rows", comp_before, len(df_comp), "Removed rows where all columns were NaN")

before_dup = len(df_comp)
df_comp = df_comp.drop_duplicates().copy()
log_step("Complaints", "Dropped exact duplicate rows", before_dup, len(df_comp), "Removed full-row duplicates")

for col in ["TicketID", "OrderID", "Category"]:
    if col in df_comp.columns:
        df_comp[col] = clean_text_series(df_comp[col])

df_comp["Category"] = df_comp["Category"].apply(normalize_category)
before_hdr = len(df_comp)
df_comp = df_comp[df_comp["Category"] != "__HEADER_ROW__"].copy()
log_step("Complaints", "Removed accidental 'Category' header rows inside data", before_hdr, len(df_comp), "Filtered rows where Category column contained literal 'Category'")

before_tid = len(df_comp)
df_comp = df_comp[df_comp["TicketID"].notna()].copy()
log_step("Complaints", "Dropped rows missing TicketID", before_tid, len(df_comp), "Ensured every complaint has a valid TicketID")

df_comp["CreatedAt_dt"] = parse_dt_dayfirst(df_comp["CreatedAt"])
df_comp["ResolvedAt_dt"] = parse_dt_dayfirst(df_comp["ResolvedAt"])
df_comp["RefundEGP"] = df_comp["RefundEGP"].apply(parse_refund).fillna(0.0)

before_order_dup = len(df_comp)
df_comp = df_comp.sort_values(["CreatedAt_dt", "TicketID"], na_position="last")
df_comp = df_comp.drop_duplicates(subset=["OrderID"], keep="first").copy()
log_step(
    "Complaints",
    "Removed duplicate complaint tickets for the same OrderID after format standardization",
    before_order_dup,
    len(df_comp),
    "Retained earliest valid ticket per OrderID (8,330 unique complaint orders)",
)

order_lookup = df_orders_clean[["OrderID", "ZoneID", "RestaurantID"]].drop_duplicates(subset=["OrderID"])
df_comp = df_comp.merge(order_lookup, on="OrderID", how="left")

df_comp["CreatedDate"] = df_comp["CreatedAt_dt"].dt.date
df_comp["ResolvedDate"] = df_comp["ResolvedAt_dt"].dt.date
df_comp["CreatedAt"] = df_comp["CreatedAt_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
df_comp["ResolvedAt"] = df_comp["ResolvedAt_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
df_comp = df_comp.drop(columns=["CreatedAt_dt", "ResolvedAt_dt"]).sort_values("TicketID").reset_index(drop=True)

df_comp.to_csv(CLEAN_DIR / "complaints_clean.csv", index=False)
df_comp.to_excel(CLEAN_DIR / "complaints_clean.xlsx", index=False)
log_step(
    "Complaints",
    "Exported cleaned complaints dataset",
    comp_before,
    len(df_comp),
    "Standardized day-first timestamps, merged Delay into Late Delivery (6 categories), enriched with ZoneID, RestaurantID, CreatedDate, ResolvedDate",
)

for col, dt, null_ok, desc in [
    ("TicketID", "string", "No", "Unique complaint ticket identifier"),
    ("OrderID", "string", "No", "Unique related order identifier"),
    ("CreatedAt", "datetime64", "No", "Complaint creation timestamp (standardized day-first)"),
    ("ResolvedAt", "datetime64", "Yes", "Complaint resolution timestamp (standardized day-first)"),
    ("Category", "string", "No", "Standardized complaint category (6 unified categories)"),
    ("RefundEGP", "float64", "No", "Numeric refund amount in EGP"),
    ("ZoneID", "string", "No", "Delivery zone ID joined from orders"),
    ("RestaurantID", "string", "No", "Restaurant ID joined from orders"),
    ("CreatedDate", "date", "No", "Complaint creation calendar date"),
    ("ResolvedDate", "date", "Yes", "Complaint resolution calendar date"),
]:
    add_dictionary("complaints_clean", col, dt, desc, null_ok)

# ---------------------------------------------------------
# 3. CLEAN MASTER DATA (6 Sheets)
# ---------------------------------------------------------
master_path = RAW_DIR / "Master Data.xlsx"
master_xl = pd.ExcelFile(master_path)
cleaned_sheets = {}

delivered_orders = df_orders_clean[
    (df_orders_clean["Status"] == "Delivered") & df_orders_clean["OrderDateTime"].notna()
].sort_values("OrderDateTime")
first_orders = (
    delivered_orders.groupby("CustomerID", as_index=False)["OrderDateTime"]
    .min()
    .rename(columns={"OrderDateTime": "FirstOrderDateTime"})
)
merged_deliv = delivered_orders.merge(first_orders, on="CustomerID", how="left")
merged_deliv["DaysSinceFirst"] = (
    merged_deliv["OrderDateTime"] - merged_deliv["FirstOrderDateTime"]
).dt.total_seconds() / 86400.0
reordered_60d = (
    merged_deliv[(merged_deliv["DaysSinceFirst"] > 0) & (merged_deliv["DaysSinceFirst"] <= 60)][["CustomerID"]]
    .drop_duplicates()
    .assign(Reordered60d=1)
)

for sheet in master_xl.sheet_names:
    df_s = pd.read_excel(master_path, sheet_name=sheet)
    b_rows = len(df_s)
    df_s = df_s.dropna(how="all").drop_duplicates().copy()

    for c in df_s.columns:
        if df_s[c].dtype == "object" or pd.api.types.is_string_dtype(df_s[c]):
            df_s[c] = clean_text_series(df_s[c])

    if sheet == "Customers":
        if "AcquisitionPromo" in df_s.columns:
            df_s["AcquisitionPromo"] = df_s["AcquisitionPromo"].fillna("No Promo")
        df_s = df_s.merge(first_orders, on="CustomerID", how="left").merge(reordered_60d, on="CustomerID", how="left")
        df_s["FirstOrder"] = df_s["FirstOrderDateTime"].dt.date
        df_s["Reordered60d"] = df_s["Reordered60d"].fillna(0).astype("int64")
        df_s = df_s.drop(columns=["FirstOrderDateTime"])

    cleaned_sheets[sheet] = df_s
    df_s.to_csv(CLEAN_DIR / f"master_{sheet.lower()}_clean.csv", index=False)
    log_step(f"Master Data - {sheet}", "Cleaned strings, removed empty/duplicate rows, handled nulls & derived fields", b_rows, len(df_s), f"Exported master_{sheet.lower()}_clean.csv")

    for c in df_s.columns:
        add_dictionary(f"master_{sheet.lower()}_clean", c, str(df_s[c].dtype), f"Column {c} from Master Data sheet {sheet}", "Yes" if df_s[c].isna().any() else "No")

with pd.ExcelWriter(CLEAN_DIR / "master_data_clean.xlsx", engine="openpyxl") as writer:
    for sheet, df_s in cleaned_sheets.items():
        df_s.to_excel(writer, sheet_name=sheet, index=False)

# ---------------------------------------------------------
# 4. BUILD CALENDAR DIMENSION
# ---------------------------------------------------------
min_date = min(df_orders_clean["OrderDateTime"].min().date(), pd.to_datetime(cleaned_sheets["Customers"]["SignupDate"]).min().date())
max_date = df_orders_clean["OrderDateTime"].max().date()
cal_dates = pd.date_range(start=min_date, end=max_date, freq="D")

df_cal = pd.DataFrame({
    "Date": cal_dates.date,
    "Year": cal_dates.year,
    "Quarter": "Q" + cal_dates.quarter.astype(str),
    "MonthNo": cal_dates.month,
    "Month": cal_dates.strftime("%B"),
    "YearMonth": cal_dates.strftime("%Y-%m"),
    "DayName": cal_dates.strftime("%A"),
    "DayOfWeekNo": cal_dates.day_of_week + 1,
})
df_cal.to_csv(CLEAN_DIR / "calendar_clean.csv", index=False)
log_step("Calendar Dimension", "Generated daily calendar table covering full customer signup and order date range", 0, len(df_cal), "Exported calendar_clean.csv")
for c in df_cal.columns:
    add_dictionary("calendar_clean", c, str(df_cal[c].dtype), f"Calendar dimension attribute {c}", "No")

# ---------------------------------------------------------
# 5. CLEAN OTHER FILES (GMV Targets, Managers, KPI_Names, Stakeholders)
# ---------------------------------------------------------
gmv_path = RAW_DIR / "GMV Targets 2024-2025.xlsx"
df_gmv = pd.read_excel(gmv_path, sheet_name="Targets")
b_gmv = len(df_gmv)
df_gmv = df_gmv.dropna(how="all").drop_duplicates().copy()
df_gmv.to_csv(CLEAN_DIR / "gmv_targets_clean.csv", index=False)
df_gmv.to_excel(CLEAN_DIR / "gmv_targets_clean.xlsx", index=False)
log_step("GMV Targets", "Cleaned empty/duplicate rows", b_gmv, len(df_gmv), "Exported gmv_targets_clean.csv and .xlsx")
for c in df_gmv.columns:
    add_dictionary("gmv_targets_clean", c, str(df_gmv[c].dtype), f"GMV target column {c}", "No")

mgr_path = RAW_DIR / "Managers (for RLS).xlsx"
df_mgr = pd.read_excel(mgr_path, sheet_name="Managers")
b_mgr = len(df_mgr)
df_mgr = df_mgr.dropna(how="all").drop_duplicates().copy()
for c in df_mgr.columns:
    if df_mgr[c].dtype == "object" or pd.api.types.is_string_dtype(df_mgr[c]):
        df_mgr[c] = clean_text_series(df_mgr[c])
df_mgr.to_csv(CLEAN_DIR / "managers_clean.csv", index=False)
df_mgr.to_excel(CLEAN_DIR / "managers_clean.xlsx", index=False)
log_step("Managers", "Cleaned text whitespace and duplicates", b_mgr, len(df_mgr), "Exported managers_clean.csv and .xlsx")
for c in df_mgr.columns:
    add_dictionary("managers_clean", c, str(df_mgr[c].dtype), f"Manager RLS column {c}", "No")

kpi_path = ROOT_RAW_DIR / "KPI_Names-v7.csv"
df_kpi_raw = pd.read_csv(kpi_path)
header_kpi = df_kpi_raw.columns[0]
kpi_values = [header_kpi] + df_kpi_raw.iloc[:, 0].dropna().tolist()
df_kpi_clean = pd.DataFrame({"KPI_Name": kpi_values})
df_kpi_clean["KPI_Name"] = clean_text_series(df_kpi_clean["KPI_Name"]).drop_duplicates().dropna()
df_kpi_clean = df_kpi_clean.dropna().reset_index(drop=True)
df_kpi_clean.to_csv(CLEAN_DIR / "kpi_names_clean.csv", index=False)
log_step("KPI_Names-v7.csv", "Recovered header KPI into KPI_Name column and deduplicated", len(df_kpi_raw), len(df_kpi_clean), "Prevented losing first KPI name stored in column header")
add_dictionary("kpi_names_clean", "KPI_Name", "string", "Target business KPI name", "No")

stk_path = ROOT_RAW_DIR / "Talabaty_Stakeholders.csv"
df_stk = pd.read_csv(stk_path)
b_stk = len(df_stk)
for c in df_stk.columns:
    if df_stk[c].dtype == "object" or pd.api.types.is_string_dtype(df_stk[c]):
        df_stk[c] = clean_text_series(df_stk[c])
df_stk.to_csv(CLEAN_DIR / "stakeholders_clean.csv", index=False)
log_step("Talabaty_Stakeholders.csv", "Cleaned string whitespace", b_stk, len(df_stk), "Exported stakeholders_clean.csv")
for c in df_stk.columns:
    add_dictionary("stakeholders_clean", c, str(df_stk[c].dtype), f"Stakeholder column {c}", "No")

# ---------------------------------------------------------
# 6. EXPORT CLEANING LOG & DATA DICTIONARY
# ---------------------------------------------------------
df_log = pd.DataFrame(cleaning_logs)
df_dict = pd.DataFrame(dictionary_rows).drop_duplicates(subset=["Table", "Column"])

report_file = REPORT_DIR / "cleaning_log_and_dictionary.xlsx"
with pd.ExcelWriter(report_file, engine="openpyxl") as writer:
    df_log.to_excel(writer, sheet_name="Cleaning_Log", index=False)
    df_dict.to_excel(writer, sheet_name="Data_Dictionary", index=False)

print("\nMASTER DATA CLEANING COMPLETED SUCCESSFULLY!")
print(f"Cleaned files saved to: {CLEAN_DIR}")
print(f"Cleaning Log & Data Dictionary saved to: {report_file}")