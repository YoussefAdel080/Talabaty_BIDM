# Live Demonstration Outline (≈10 minutes)

1. **Problem & KPIs (1 min):** Talabaty, 3 cities, 144,787 orders, 2023–2025; four problems: lateness, retention/promos, complaints/refunds, targets.
2. **Warehouse & ETL (1.5 min):** Star schema in `warehouse.db` (12 tables), cleaning rules, 100% referential integrity (`02_Data_Warehouse_and_Clean_Data`).
3. **OLAP (2 min):** ROLAP choice and the five operations Q1–Q10 (`03_OLAP_and_SQL`): Roll-Up, Drill-Down, Slice, Dice, Pivot.
4. **EDA & Data Mining (2 min):** RFM K-Means (K=4), late-delivery Random Forest (ROC-AUC 0.656, top-decile lift 3.33x), association rules (`04_EDA_and_Data_Mining`).
5. **Dashboards (2 min):** Streamlit (`05_Python_Dashboard/run_dashboard.bat`) then Power BI (`06_PowerBI/Talabaty.pbix`).
6. **Insights & recommendations (1.5 min):** Stage 7 table (Alexandria Thu/Fri peak, Cloud Kitchen quality, Lapsed Champions win-back, retire FREEDEL25, closed-restaurant cancellations).
