# Person 5 — Exploratory Data Analysis (EDA) Deliverables

## Contents
- `run_eda.py`: Standalone Python EDA & feature-engineering script reading from `warehouse.db` and generating all features, summaries, and charts.
- `eda.ipynb`: Jupyter Notebook version for interactive step-by-step inspection.
- `orders_eda_features.csv`: Clean order-level feature dataset (`144,787` rows) ready for Person 6 (Data Mining).
- `summaries/`: CSV tables for Yearly, City, Zone, Restaurant Type, Complaint Categories, and Cancellation Reasons.
- `charts/`: Visual charts (`eda_overview_charts.png`, `eda_hourly_and_complaints.png`).
- `warehouse.db`: Final cleaned 3-year Data Warehouse (`2023–2025`).

## How to Verify Everything Works
1. Open the folder containing `run_eda.py` and `warehouse.db`.
2. Run:
   ```bash
   python run_eda.py
   ```
3. Confirm the printed counts match:
   - Total orders: `144,787` (`140,002` delivered, `4,785` cancelled)
   - Late (>45 min) rate on delivered orders: `7.57%`
   - Total complaints: `8,330` (Total refund: `1,008,094.0` EGP)
   - `orders_eda_features.csv`, `summaries/*.csv`, and `charts/*.png` are updated automatically.
