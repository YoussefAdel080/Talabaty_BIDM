-- ============================================================================
-- Talabaty BIDM Project — Stage 3: Multi-Dimensional OLAP Queries (ROLAP / SQLite)
-- Data Source: warehouse.db (2023-01-01 to 2025-12-31)
-- Standardized Definitions:
--   * Delivered Scope: Status = 'Delivered' (140,002 orders and 4,785 cancelled excluded)
--   * Late Cutoff: Status = 'Delivered' AND DeliveryMinutes > 45 (7.57% overall)
--   * GMV Formula: Subtotal + Fee - PromoDiscount
--   * Complaint Deduplication: Aggregated per OrderId first (8,330 unique tickets)
-- ============================================================================

-- Q1. ROLL-UP: Restaurant -> Restaurant Type (Complaint Rate %)
WITH tickets AS (
    SELECT OrderId, COUNT(*) AS n_tickets
    FROM FactComplaints
    GROUP BY OrderId
)
SELECT
    r.Type AS restaurant_type,
    COUNT(*) AS delivered_orders,
    SUM(COALESCE(t.n_tickets, 0)) AS tickets,
    ROUND(100.0 * SUM(COALESCE(t.n_tickets, 0)) / COUNT(*), 2) AS complaint_rate_pct
FROM FactOrders o
JOIN DimRestaurant r ON r.RestaurantId = o.RestaurantId
LEFT JOIN tickets t ON t.OrderId = o.OrderId
WHERE o.Status = 'Delivered'
GROUP BY r.Type
ORDER BY complaint_rate_pct DESC;

-- Q2. ROLL-UP ACROSS TIME: Restaurant Type Complaint Rate by Year
WITH tickets AS (
    SELECT OrderId, COUNT(*) AS n_tickets
    FROM FactComplaints
    GROUP BY OrderId
)
SELECT
    c.Year AS year,
    r.Type AS restaurant_type,
    COUNT(*) AS delivered_orders,
    ROUND(100.0 * SUM(COALESCE(t.n_tickets, 0)) / COUNT(*), 2) AS complaint_rate_pct
FROM FactOrders o
JOIN DimRestaurant r ON r.RestaurantId = o.RestaurantId
JOIN DimCalendar c ON c.Date = o.OrderDate
LEFT JOIN tickets t ON t.OrderId = o.OrderId
WHERE o.Status = 'Delivered'
GROUP BY c.Year, r.Type
ORDER BY c.Year, complaint_rate_pct DESC;

-- Q3. DRILL-DOWN (Level 1): City -> Zone (Alexandria)
SELECT
    z.ZoneName AS zone_name,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(o.DeliveryMinutes), 1) AS avg_minutes,
    ROUND(100.0 * AVG(CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END), 1) AS late_pct
FROM FactOrders o
JOIN DimZone z ON z.ZoneId = o.ZoneId
WHERE o.Status = 'Delivered'
  AND z.CityName = 'Alexandria'
GROUP BY z.ZoneName
ORDER BY late_pct DESC;

-- Q4. DRILL-DOWN (Level 2): Zone -> Restaurant (Worst Zone: Sidi Gaber, >200 Delivered Orders)
SELECT
    r.RestaurantName AS restaurant_name,
    r.Type AS restaurant_type,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(o.DeliveryMinutes), 1) AS avg_minutes,
    ROUND(100.0 * AVG(CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END), 1) AS late_pct
FROM FactOrders o
JOIN DimRestaurant r ON r.RestaurantId = o.RestaurantId
JOIN DimZone z ON z.ZoneId = o.ZoneId
WHERE o.Status = 'Delivered'
  AND z.ZoneName = 'Sidi Gaber'
GROUP BY r.RestaurantId, r.RestaurantName, r.Type
HAVING COUNT(*) > 200
ORDER BY late_pct DESC
LIMIT 6;

-- Q5. SLICE: FREEDEL25 Acquisition Cohort (60-Day Return Segment)
WITH firsts AS (
    SELECT CustomerId, MIN(OrderDateTime) AS first_order
    FROM FactOrders
    WHERE Status = 'Delivered'
    GROUP BY CustomerId
),
seconds AS (
    SELECT f.CustomerId, MIN(o.OrderDateTime) AS second_order
    FROM firsts f
    JOIN FactOrders o
      ON o.CustomerId = f.CustomerId
     AND o.Status = 'Delivered'
     AND o.OrderDateTime > f.first_order
    GROUP BY f.CustomerId
)
SELECT
    CASE
        WHEN s.second_order IS NULL THEN '1. Never came back'
        WHEN julianday(s.second_order) - julianday(f.first_order) <= 60 THEN '2. Back within 60 days'
        ELSE '3. Back after 60 days'
    END AS segment,
    COUNT(*) AS customers
FROM firsts f
JOIN DimCustomer c ON c.CustomerId = f.CustomerId
LEFT JOIN seconds s ON s.CustomerId = f.CustomerId
WHERE c.AcquisitionPromoCode = 'FREEDEL25'
GROUP BY segment
ORDER BY segment;

-- Q6. COHORT COMPARISON: 60-Day Return Rate by Acquisition Promo and Year
WITH firsts AS (
    SELECT CustomerId, MIN(OrderDateTime) AS first_order
    FROM FactOrders
    WHERE Status = 'Delivered'
    GROUP BY CustomerId
),
seconds AS (
    SELECT f.CustomerId, MIN(o.OrderDateTime) AS second_order
    FROM firsts f
    JOIN FactOrders o
      ON o.CustomerId = f.CustomerId
     AND o.Status = 'Delivered'
     AND o.OrderDateTime > f.first_order
    GROUP BY f.CustomerId
)
SELECT
    substr(f.first_order, 1, 4) AS first_year,
    COALESCE(c.AcquisitionPromoCode, 'No promo') AS cohort,
    COUNT(*) AS customers,
    SUM(CASE WHEN s.second_order IS NOT NULL
              AND julianday(s.second_order) - julianday(f.first_order) <= 60
             THEN 1 ELSE 0 END) AS came_back_60d,
    ROUND(100.0 * SUM(CASE WHEN s.second_order IS NOT NULL
                            AND julianday(s.second_order) - julianday(f.first_order) <= 60
                           THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct
FROM firsts f
JOIN DimCustomer c ON c.CustomerId = f.CustomerId
LEFT JOIN seconds s ON s.CustomerId = f.CustomerId
GROUP BY first_year, cohort
ORDER BY first_year, pct DESC;

-- Q7. DICE: Alexandria + Thursday/Friday + After 18:00 (Per Year)
SELECT
    cal.Year AS year,
    CASE CAST(strftime('%w', o.OrderDateTime) AS INTEGER)
        WHEN 4 THEN 'Thursday'
        WHEN 5 THEN 'Friday'
    END AS day_name,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(o.DeliveryMinutes), 1) AS avg_minutes,
    ROUND(100.0 * AVG(CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END), 1) AS late_pct
FROM FactOrders o
JOIN DimCalendar cal ON cal.Date = o.OrderDate
JOIN DimZone z ON z.ZoneId = o.ZoneId
WHERE o.Status = 'Delivered'
  AND z.CityName = 'Alexandria'
  AND CAST(strftime('%w', o.OrderDateTime) AS INTEGER) IN (4, 5)
  AND CAST(strftime('%H', o.OrderDateTime) AS INTEGER) >= 18
GROUP BY cal.Year, CAST(strftime('%w', o.OrderDateTime) AS INTEGER)
ORDER BY cal.Year, CAST(strftime('%w', o.OrderDateTime) AS INTEGER);

-- Q8. DICE COMPARISON: Rest of Alexandria (Per Year)
SELECT
    cal.Year AS year,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(o.DeliveryMinutes), 1) AS avg_minutes,
    ROUND(100.0 * AVG(CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END), 1) AS late_pct
FROM FactOrders o
JOIN DimCalendar cal ON cal.Date = o.OrderDate
JOIN DimZone z ON z.ZoneId = o.ZoneId
WHERE o.Status = 'Delivered'
  AND z.CityName = 'Alexandria'
  AND NOT (
      CAST(strftime('%w', o.OrderDateTime) AS INTEGER) IN (4, 5)
      AND CAST(strftime('%H', o.OrderDateTime) AS INTEGER) >= 18
  )
GROUP BY cal.Year
ORDER BY cal.Year;

-- Q9. PIVOT: Weekday Rows x City Columns (Late % of Delivered Orders, 2023-2025)
SELECT
    CASE CAST(strftime('%w', o.OrderDateTime) AS INTEGER)
        WHEN 1 THEN 'Monday'
        WHEN 2 THEN 'Tuesday'
        WHEN 3 THEN 'Wednesday'
        WHEN 4 THEN 'Thursday'
        WHEN 5 THEN 'Friday'
        WHEN 6 THEN 'Saturday'
        WHEN 0 THEN 'Sunday'
    END AS day_name,
    ROUND(100.0 * AVG(CASE WHEN z.CityName = 'Alexandria'
                           THEN (CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END)
                      END), 1) AS Alexandria,
    ROUND(100.0 * AVG(CASE WHEN z.CityName = 'Cairo'
                           THEN (CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END)
                      END), 1) AS Cairo,
    ROUND(100.0 * AVG(CASE WHEN z.CityName = 'Giza'
                           THEN (CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END)
                      END), 1) AS Giza
FROM FactOrders o
JOIN DimZone z ON z.ZoneId = o.ZoneId
WHERE o.Status = 'Delivered'
GROUP BY CAST(strftime('%w', o.OrderDateTime) AS INTEGER)
ORDER BY CASE CAST(strftime('%w', o.OrderDateTime) AS INTEGER)
             WHEN 0 THEN 7
             ELSE CAST(strftime('%w', o.OrderDateTime) AS INTEGER)
         END;

-- Q10. YEAR-LEVEL ROLL-UP: Orders, Delivered, GMV, Avg Minutes, Late %
SELECT
    cal.Year AS year,
    COUNT(*) AS orders,
    SUM(CASE WHEN o.Status = 'Delivered' THEN 1 ELSE 0 END) AS delivered_orders,
    ROUND(SUM(CASE WHEN o.Status = 'Delivered'
                   THEN (o.Subtotal + o.Fee - o.PromoDiscount)
              END), 0) AS gmv_egp,
    ROUND(AVG(CASE WHEN o.Status = 'Delivered' THEN o.DeliveryMinutes END), 1) AS avg_minutes,
    ROUND(100.0 * AVG(CASE WHEN o.Status = 'Delivered'
                           THEN (CASE WHEN o.DeliveryMinutes > 45 THEN 1.0 ELSE 0.0 END)
                      END), 2) AS late_pct
FROM FactOrders o
JOIN DimCalendar cal ON cal.Date = o.OrderDate
GROUP BY cal.Year
ORDER BY cal.Year;
