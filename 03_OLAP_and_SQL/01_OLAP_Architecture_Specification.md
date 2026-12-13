# Stage 3 (Part A): OLAP Server Architecture Specification & Technical Justification

**Project:** Talabaty Food-Delivery Business Intelligence & Data Mining (BIDM) System  
**Role:** Person 4 — OLAP Architecture & Technical Documenter  
**Data Warehouse Engine:** SQLite 3 Relational Star Schema (`warehouse.db`)  

---

## 1. Executive Summary
For the Talabaty analytical ecosystem (covering **144,787 orders**, **8,330 deduplicated complaint tickets**, and **10 dimension/reference tables** from January 2023 to December 2025), **ROLAP (Relational OLAP)** deployed directly on top of a normalized **Star Schema relational database (`SQLite`)** is selected as the primary OLAP server architecture.

---

## 2. Comparative Evaluation of OLAP Architectures

| Evaluation Criterion | ROLAP (Relational OLAP — Selected) | MOLAP (Multidimensional OLAP) | HOLAP (Hybrid OLAP) | Specialized SQL / Columnar MPP |
| :--- | :--- | :--- | :--- | :--- |
| **Storage Mechanism** | Relational Star Schema tables (`FactOrders`, `FactComplaints`, `Dim*`) in SQLite. | Pre-aggregated proprietary multidimensional array cubes on disk/RAM. | Detailed base data in RDBMS + summary aggregations in MOLAP cubes. | Distributed columnar storage (e.g., Snowflake, BigQuery, ClickHouse). |
| **Sparsity Handling** | **Excellent:** Stores only existing transactions (`144,787` rows); zero empty cells. | **Poor for high-cardinality dimensions:** `24,425 customers × 120 restaurants × 1,096 days` yields >99.99% empty cells (cube explosion). | Moderate; still requires cube maintenance for high-level summaries. | Good, but introduces unnecessary infrastructure overhead for ~145K rows. |
| **Query Latency (~145K Rows)** | **Sub-second (< 0.15s)** for Slice, Dice, Roll-Up, Drill-Down, and Pivot via indexed joins. | Millisecond latency on pre-computed slices, but high cube build/refresh latency. | Fast on pre-aggregated slices; falls back to SQL joins for drill-through. | Sub-second, but overkill for local/single-node deployment. |
| **Data Refresh & ETL Agility** | **Immediate:** Appending new monthly CSVs (`ORDERS_YYYY-MM`) updates analytical views instantly with zero cube rebuild. | Requires scheduled full or incremental cube reprocessing after every ETL load. | Requires dual synchronization between relational tables and cube partitions. | Requires cloud ingestion pipelines and warehouse cluster management. |
| **Cross-Stack Integration** | **Native:** Single `warehouse.db` connects directly to SQL CLI, Python (`pandas`/`sqlite3`), Streamlit, and Power BI. | Requires proprietary MDX/XMLA connectors; poor native interoperability with Python scripts. | Splits logic across SQL and multidimensional cube engines. | Requires cloud credentials, network connectivity, and licensing costs. |
| **Row-Level Security (RLS)** | **Transparent:** Driven directly by `RefManagers` table (`CityName` scope for Cairo, Giza, Alexandria, and All). | Complex cell-level security rules inside cube metadata. | Must be enforced in two separate layers (RDBMS + Cube). | Supported via policies, but adds administration overhead. |

---

## 3. Technical Justification for Selecting ROLAP

### 3.1 Natural Fit with the Star Schema Design
Talabaty's warehouse is modeled as a classic **Star Schema** centered around two fact tables (`FactOrders` at order-level grain and `FactComplaints` at unique complaint-ticket grain) linked via foreign keys to `DimCalendar`, `DimCustomer`, `DimRestaurant`, `DimZone`, `DimCity`, `DimRider`, and `DimPromo`, alongside governance/reference tables (`RefTargets`, `RefManagers`, `RefCostAssumptions`). ROLAP translates multi-dimensional analytical operations directly into standard SQL `JOIN`, `WHERE`, `GROUP BY`, `CASE`, and CTE (`WITH`) expressions without intermediate data translation.

### 3.2 Avoidance of Dimensional Sparsity & Cube Explosion
In Talabaty, crossing `DimCustomer` (`24,425` rows) × `DimRestaurant` (`120` rows) × `DimZone` (`12` rows) × `DimCalendar` (`1,096` active dates) generates over **38.5 billion theoretical cells**, whereas only **144,787 actual orders** exist (density `< 0.0004%`). A pure MOLAP cube would suffer severe sparsity overhead or require excluding granular customer/order drill-downs—which are essential for Cohort 60-day retention (`Q5`, `Q6`) and Zone-to-Restaurant drill-downs (`Q3`, `Q4`).

### 3.3 Single Source of Truth Across the 9-Member Team Pipeline
Using SQLite-backed ROLAP eliminates data duplication across team workflows:
- **Stage 3 (OLAP & SQL):** Executes `Q1–Q10` directly on `warehouse.db`.
- **Stage 4 (EDA):** Queries `FactOrders`, `FactComplaints`, and dimension tables via `sqlite3` to generate `orders_eda_features.csv` and statistical summaries.
- **Stage 5 (Data Mining):** Runs RFM Clustering, Delay/Cancellation Classification, and Association Rule Mining against the exact same warehouse tables and KPI definitions.
- **Stage 6 (Power BI & Streamlit):** Connects directly to `warehouse.db` / exported warehouse tables while enforcing manager-level RLS (`RefManagers`).

### 3.4 Mapping of the Five Core OLAP Operations to ROLAP SQL
1. **Roll-Up (`Q1`, `Q2`, `Q10`):** Climbs concept hierarchies (`RestaurantId -> Type`, `OrderDate -> Year`) using `GROUP BY` aggregations and pre-deduplicated complaint CTEs (`WITH tickets AS (...)`) to prevent double-counting.
2. **Drill-Down (`Q3`, `Q4`):** Navigates down geographic and organizational hierarchies (`CityName = 'Alexandria' -> ZoneName -> RestaurantName`) using hierarchical filtering and `HAVING COUNT(*) > 200` significance thresholds.
3. **Slice (`Q5`, `Q6`):** Isolates a single dimension slice (`AcquisitionPromoCode = 'FREEDEL25'`) and computes longitudinal 60-day customer return windows via self-joins and `julianday()` date arithmetic.
4. **Dice (`Q7`, `Q8`):** Applies multi-dimensional predicates simultaneously across Geography (`CityName = 'Alexandria'`), Day of Week (`Thursday, Friday`), and Time of Day (`Hour >= 18`) against the rest of the city.
5. **Pivot (`Q9`):** Rotates row values (`CityName`: Alexandria, Cairo, Giza) into comparative columns across weekday rows (`Monday`–`Sunday`) using conditional aggregation (`AVG(CASE WHEN z.CityName = ...)`).
