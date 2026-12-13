# Talabaty – Business Intelligence & Data Mining (BIDM)

An end-to-end analytics project for **Talabaty**, a food-delivery company operating in Cairo, Giza and Alexandria (Egypt). It takes three years of raw order data (2023–2025) through cleaning, a star-schema data warehouse, OLAP analysis, exploratory analysis, data mining, two interactive dashboards, and concrete business recommendations.

Built as the capstone project for the **Business Intelligence & Data Mining** course, Faculty of Business, MIS Department (4th year), following the seven required stages.

---

## At a glance

| | |
|---|---|
| Period | January 2023 – December 2025 |
| Orders | 144,787 (140,002 delivered, 4,785 cancelled) |
| Customers / restaurants / riders / zones | 24,425 / 120 / 180 / 12 |
| Complaint tickets | 8,330 (refunds: 1,008,094 EGP) |
| Delivered GMV | 51,582,266 EGP (`Subtotal + Fee − Discount`) |
| Late deliveries (> 45 min) | 7.57% of delivered orders |
| Warehouse | SQLite star schema, 12 tables (`warehouse.db`) |
| OLAP architecture | ROLAP, queries Q1–Q10 covering all five OLAP operations |
| Dashboards | Streamlit + Plotly and Microsoft Power BI |

## The business problem

Talabaty's management asked four questions:

1. **Delivery speed** – are deliveries still fast, and where and when do they run late?
2. **Retention and promotions** – do the customers we pay to acquire (promo codes) come back?
3. **Complaints and refunds** – which restaurants and issues drive complaints and refund cost?
4. **Targets** – are the cities on track against their monthly GMV targets?

Stakeholders and their data scope (used for row-level security) are in `02_Data_Warehouse_and_Clean_Data/data_cleaned/stakeholders_clean.csv` and `managers_clean.csv`.

---

## Repository layout

```
Talabaty_BIDM/
├── 01_Project_Requirements_and_Reports/
│   ├── BIDM_Project_Requirements_Summary …pdf   course brief (7 stages, deliverables)
│   ├── 03_Talabaty_Complete_7_Stages_Project_Report.docx   full project report
│   └── DATA_QUALITY_AND_DICTIONARY.md           profiling results, cleaning rules, data dictionary
├── 02_Data_Warehouse_and_Clean_Data/
│   ├── warehouse.db                             the data warehouse (SQLite, 12 tables)
│   ├── data_cleaned/                            cleaned CSVs (orders, complaints, master data, targets…)
│   └── etl_scripts/                             01 profiling → 02 inspection → 03 cleaning → 04 validation
├── 03_OLAP_and_SQL/
│   ├── 01_OLAP_Architecture_Specification.md    why ROLAP
│   ├── 02_OLAP_Stage3_Clean_SQL.sql             queries Q1–Q10
│   └── Talabaty Stage 3 OLAP.pdf                OLAP report
├── 04_EDA_and_Data_Mining/
│   ├── eda_deliverables/                        run_eda.py, eda.ipynb, feature table, summaries, charts
│   ├── talabaty_data_mining_v2/                 clustering + classification notebook and outputs
│   └── gina_Data_Mining_v2/                     association rules, complaint patterns, insights
├── 05_Python_Dashboard/                         Streamlit app (app.py, run_dashboard.bat)
├── 06_PowerBI/                                  Talabaty.pbix + readable PDF summary
├── 07_Live_Demo_Outline.md                      10-minute demo plan
└── PACKAGE_INDEX_AR.md                          short Arabic index of the package
```

Some notes and READMEs inside the stage folders are written in Arabic or Egyptian Arabic. The report, data dictionary and code comments are mostly English.

---

## Quick start

### Requirements

- Python 3.9 or newer
- For the dashboard: `streamlit`, `plotly`, `pandas`, `numpy` (pinned in `05_Python_Dashboard/requirements.txt`)
- For the notebooks: `scikit-learn`, `matplotlib`, `jupyter` in addition to the above
- For the Power BI report: Power BI Desktop (Windows)

### Run the Streamlit dashboard

```bash
cd 05_Python_Dashboard
pip install -r requirements.txt
streamlit run app.py
```

On Windows you can double-click `run_dashboard.bat` instead, which also applies the orange theme.

The app finds `warehouse.db` and the data-mining outputs automatically if you keep the package folder structure. If you move the app, put `warehouse.db` next to `app.py` or set the `TALABATY_DB` environment variable to its full path. The app opens the database read-only.

### Open the Power BI report

Open `06_PowerBI/Talabaty.pbix` in Power BI Desktop. `Talabaty_PowerBI_Readable.pdf` is a printable summary of the report if you do not have Power BI.

### Query the warehouse directly

```bash
sqlite3 02_Data_Warehouse_and_Clean_Data/warehouse.db
```

```python
import sqlite3, pandas as pd
con = sqlite3.connect("02_Data_Warehouse_and_Clean_Data/warehouse.db")
orders = pd.read_sql("SELECT * FROM FactOrders", con)
```

---

## Stage by stage

### Stage 1 – Business problem and KPIs

Defined in the report (`01_…/03_Talabaty_Complete_7_Stages_Project_Report.docx`, Stage 1) with stakeholders, row-level-security scope and the standard KPI list (`kpi_names_clean.csv`).

### Stage 2 – Data warehouse and ETL

Raw inputs: 36 monthly order files (Jan 2023 – Dec 2025), a complaints CRM export, master data (zones, restaurants, customers, riders, promos, costs), GMV targets, managers and KPI/stakeholder lists. The raw files are **not** included in this package; the cleaned output is.

Warehouse tables (`02_Data_Warehouse_and_Clean_Data/warehouse.db`):

| Layer | Table | Rows | Grain / purpose |
|---|---|---:|---|
| Fact | `FactOrders` | 144,787 | one row per order |
| Fact | `FactComplaints` | 8,330 | one row per complaint ticket |
| Dimension | `DimCalendar` | 2,891 | one row per day |
| Dimension | `DimCustomer` | 24,425 | customers (signup, city, zone, acquisition promo, `Reordered60D`) |
| Dimension | `DimRestaurant` | 120 | restaurants (zone, type, cuisine, commission) |
| Dimension | `DimRider` | 180 | riders (city, join date) |
| Dimension | `DimPromo` | 2 | `WELCOME20`, `FREEDEL25` |
| Dimension | `DimZone` | 12 | zones within cities |
| Dimension | `DimCity` | 3 | Cairo, Giza, Alexandria |
| Reference | `RefTargets` | 6 | monthly GMV targets per city and year |
| Reference | `RefManagers` | 4 | manager scope for row-level security |
| Reference | `RefCostAssumptions` | 1 | rider cost per delivered order (30 EGP) |

`FactOrders` is the center of the star. It joins to the calendar, customer, restaurant, zone, rider and promo dimensions; `DimZone` snowflakes out to `DimCity`. `FactComplaints` links to `FactOrders` and the calendar.

**Main cleaning rules** (full detail in `DATA_QUALITY_AND_DICTIONARY.md`):

- Column names unified across years (`Fee` / `PromoDiscount` in 2025 files became `DeliveryFee` / `Discount`), with a `SourceFile` column for traceability.
- Empty `PromoCode` became `No Promo` and empty `CancelReason` became `Not Applicable`. Empty `RiderID` and `DeliveryMinutes` were kept for cancelled orders, since no rider delivers them.
- Complaints: removed empty rows, exact duplicates, stray header rows and tickets repeated for the same order; unified day-first dates; converted refunds to numbers; merged `Delay` into `Late Delivery`, leaving six standard categories.
- Added calculated fields: `OrderDate`, `Hour`, `Peak` / `IsPeak`, `IsDelivered`, `IsLate45`, `GMV`; added `FirstOrder` and `Reordered60d` to customers; built the calendar table.
- Validation after cleaning: unique order IDs, zero orphan keys and zero negative amounts.

### Stage 3 – OLAP

ROLAP on the relational star schema, chosen over MOLAP/HOLAP because the order data is extremely sparse across customer × restaurant × zone × day, refreshes are immediate, and the same database serves SQL, Python, Streamlit and Power BI (rationale in `01_OLAP_Architecture_Specification.md`).

| Query | OLAP operation | Question |
|---|---|---|
| Q1 | Roll-up | Complaint rate from restaurant up to restaurant type |
| Q2 | Roll-up over time | Complaint rate by restaurant type and year |
| Q3 | Drill-down | Alexandria: city → zone |
| Q4 | Drill-down | Worst zone → restaurants (over 200 delivered orders) |
| Q5 | Slice | `FREEDEL25` acquisition cohort, 60-day return |
| Q6 | Cohort comparison | 60-day return by acquisition promo and year |
| Q7 | Dice | Alexandria, Thursday/Friday, after 18:00, per year |
| Q8 | Dice comparison | Rest of Alexandria for comparison |
| Q9 | Pivot | Weekday rows × city columns, late % |
| Q10 | Roll-up | Yearly orders, delivered, GMV, average minutes, late % |

Run them with:

```bash
sqlite3 02_Data_Warehouse_and_Clean_Data/warehouse.db ".read 03_OLAP_and_SQL/02_OLAP_Stage3_Clean_SQL.sql"
```

### Stage 4 – Exploratory data analysis

`04_EDA_and_Data_Mining/eda_deliverables/` reads the warehouse, engineers order-level features, and writes `orders_eda_features.csv` (the input for data mining), summary tables (year, city, zone, restaurant type, complaint categories, cancellation reasons) and charts.

```bash
cd 04_EDA_and_Data_Mining/eda_deliverables
python run_eda.py      # needs warehouse.db in this folder (copy it here)
```

Check values to confirm it ran correctly: 144,787 orders (140,002 delivered, 4,785 cancelled), late rate 7.57%, 8,330 complaints, 1,008,094 EGP refunded.

### Stage 5 – Data mining

| Technique | Where | Result |
|---|---|---|
| **Clustering** (RFM + K-Means, K = 4) | `talabaty_data_mining_v2/` | "Lapsed Champions" are 21.7% of customers (5,243) and 50.5% of GMV. 36.4% of customers ordered only once, and 56.3% of those came from `FREEDEL25`. |
| **Classification: late delivery** (> 45 min) | `talabaty_data_mining_v2/` | Random Forest: ROC-AUC 0.656, PR-AUC 0.269 (0.08 by chance). The riskiest 10% of orders catch 33.3% of late deliveries (lift 3.33×). Removing time and peak features drops ROC-AUC to 0.529. |
| **Classification: cancellation** | `talabaty_data_mining_v2/` | ROC-AUC 0.534, almost random: cancellation cannot be predicted from pre-delivery order features. |
| **Association rules** | `gina_Data_Mining_v2/` | Alexandria + Thursday/Friday from 18:00 → late delivery, lift 3.32 (25.13% late). Late delivery → complaint, lift 2.51. Cloud Kitchen → complaint, lift 1.55. |
| **Complaint patterns** | `gina_Data_Mining_v2/` | Food Quality, Missing Item and Wrong Order make up 69.46% of tickets. Cloud Kitchens account for 62.20% of tickets. |

The notebook needs `orders_eda_features.csv` and `warehouse.db` in the same folder (copy them from `eda_deliverables`) and takes about 4 minutes. It writes `mining_outputs/` (CSV tables and PNG figures), which the dashboard reads. The association-rule scripts are `gina_Data_Mining_v2/mining_patterns.py` and `inspect_warehouse.py`; the write-up is `MINING_INSIGHTS.md`.

### Stage 6 – Dashboards

**Streamlit + Plotly** (`05_Python_Dashboard/app.py`), six pages:

1. Business overview
2. Delivery speed
3. Customer retention
4. Restaurant detail
5. Insights (fixed to 2025, whole company)
6. Data mining (customer segments, late-delivery model, cancellation, association rules, business summary)

Sidebar filters: year, city, zone, acquisition promo, restaurant type and peak/off-peak. A **"Viewing as"** selector demonstrates row-level security: each manager from `RefManagers` only sees the cities in their scope.

**Power BI** (`06_PowerBI/Talabaty.pbix`) is built on the same warehouse model with the same orange theme and KPI definitions.

### Stage 7 – Business insights and recommendations

| Priority | Finding | Recommended action |
|---|---|---|
| Critical | Alexandria Thursday/Friday evenings run late (about 38% late in 2025 versus 7.57% overall) | Add riders on surge shifts in the affected zones (for example Sidi Gaber) |
| Critical | Cloud Kitchens generate 62.20% of complaints (9.22% complaint rate versus 3.82% for restaurants) | Enforce packaging and packing-checklist standards for partner kitchens |
| High | Lapsed Champions hold about half of GMV | Targeted win-back campaign after 45–60 days of inactivity |
| High | `FREEDEL25` brings one-time customers (28.5% return within 60 days) | Retire standalone free-delivery acquisition promos; follow up after the first order |
| Medium | 30.64% of cancellations (1,466) are "restaurant closed" | Sync restaurant opening hours automatically so closed kitchens are paused |

The full table with expected impact and suggested KPIs is in the report (Stage 7).

---

## KPI definitions and known differences

| KPI | Official definition | Variant used elsewhere |
|---|---|---|
| GMV | `Subtotal + Fee − Discount`, delivered orders only (51,582,266 EGP) | Data-mining RFM uses `Subtotal` only (48,472,113 EGP) |
| Peak | `FactOrders.Peak`: every day 17:00–22:59 | Course brief: Thursday/Friday from 19:00; EDA evening peak: 18:00–22:59 |
| Late delivery | `DeliveryMinutes > 45`, delivered orders | same everywhere |
| Complaints | 8,330 unique tickets (Cloud Kitchen 5,181, Restaurant 2,629, Cafe 520) | same everywhere |

The differences change absolute numbers slightly but not the conclusions. Appendix B of the report reconciles them.

---

## Reproducing the pipeline

The ETL scripts in `02_…/etl_scripts/` expect the raw files in a `data_raw/` folder next to `data_cleaned/`. The raw files are not part of this package, so the scripts cannot be rerun here. The cleaned CSVs and `warehouse.db` are provided, so every later stage can be rerun:

1. `etl_scripts/01_data_profiling.py` → `02_deep_inspection.py` → `03_clean_data.py` → `04_validate_clean_data.py` (needs raw data)
2. Run the Q1–Q10 queries on `warehouse.db`
3. `python run_eda.py`
4. Run `talabaty_data_mining_v2.ipynb`
5. `streamlit run app.py`

## Notes and limitations

- `05_Python_Dashboard/README_PENDING_DELIVERABLES.txt` is an old to-do list. The dashboard, Power BI report and demo outline are all present now, so you can delete it.
- Cancellation is not predictable from the available features; the report recommends collecting live restaurant-status data before investing in a model.
- Complaints have structured categories only (no free text), so no text mining was applied.
- Tickets are limited to one per order after de-duplication.

## Live demo

`07_Live_Demo_Outline.md` has a 10-minute walkthrough: problem and KPIs, warehouse and ETL, OLAP, EDA and mining, both dashboards, and the recommendations.

## Credits

Course project for Business Intelligence & Data Mining, Faculty of Business, MIS Department. The role split across the nine team members is listed in the appendix of the project report.
