from pathlib import Path
import sqlite3
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")


def find_warehouse_db() -> Path:
    here = Path(__file__).resolve().parent
    candidates = [
        here / "warehouse.db",
        here.parent / "warehouse.db",
        here.parent / "gina_Data_Mining_v2" / "warehouse.db",
        Path("warehouse.db"),
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("لم يتم العثور على warehouse.db. ضعه بجوار مجلد المشروع أو بداخله.")


def main():
    db_path = find_warehouse_db()
    out_dir = Path(__file__).resolve().parent
    summaries_dir = out_dir / "summaries"
    charts_dir = out_dir / "charts"
    summaries_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    orders = pd.read_sql("SELECT * FROM FactOrders;", conn)
    complaints = pd.read_sql("SELECT * FROM FactComplaints;", conn)
    restaurants = pd.read_sql("SELECT * FROM DimRestaurant;", conn)
    zones = pd.read_sql("SELECT * FROM DimZone;", conn)
    customers = pd.read_sql("SELECT * FROM DimCustomer;", conn)
    calendar = pd.read_sql("SELECT * FROM DimCalendar;", conn)
    conn.close()

    orders["OrderDateTime_dt"] = pd.to_datetime(orders["OrderDateTime"], errors="coerce")
    orders["Subtotal"] = pd.to_numeric(orders["Subtotal"], errors="coerce").fillna(0.0)
    orders["Fee"] = pd.to_numeric(orders["Fee"], errors="coerce").fillna(0.0)
    orders["PromoDiscount"] = pd.to_numeric(orders["PromoDiscount"], errors="coerce").fillna(0.0)
    orders["DeliveryMinutes"] = pd.to_numeric(orders["DeliveryMinutes"], errors="coerce")
    orders["GMV"] = orders["Subtotal"] + orders["Fee"] - orders["PromoDiscount"]

    refund_col = "RefundEgp" if "RefundEgp" in complaints.columns else "RefundEGP"
    complaints[refund_col] = pd.to_numeric(complaints[refund_col], errors="coerce").fillna(0.0)
    complaints["CreatedAt_dt"] = pd.to_datetime(complaints["CreatedAt"], errors="coerce")
    complaints["ResolvedAt_dt"] = pd.to_datetime(complaints["ResolvedAt"], errors="coerce")
    res_hrs = (complaints["ResolvedAt_dt"] - complaints["CreatedAt_dt"]).dt.total_seconds() / 3600.0
    complaints["ResolutionHours"] = np.where(res_hrs >= 0, res_hrs, np.nan)

    df = orders.merge(
        restaurants[["RestaurantId", "RestaurantName", "Type", "Cuisine", "CommissionPct"]],
        on="RestaurantId",
        how="left",
    )
    df = df.merge(zones[["ZoneId", "ZoneName", "CityName"]], on="ZoneId", how="left")
    df = df.merge(
        calendar[["Date", "Year", "Quarter", "MonthNo", "YearMonth"]],
        left_on="OrderDate",
        right_on="Date",
        how="left",
    )

    cust_cols = ["CustomerId"]
    for col in ["AcquisitionChannel", "AcquisitionPromoCode"]:
        if col in customers.columns:
            cust_cols.append(col)
    df = df.merge(customers[cust_cols], on="CustomerId", how="left")

    # Aggregate complaints per OrderId prior to join to prevent order duplication
    comp_counts = complaints.groupby("OrderId").size().rename("TicketCount")
    comp_refunds = complaints.groupby("OrderId")[refund_col].sum().rename("RefundTotal")
    comp_cats = complaints.groupby("OrderId")["Category"].first().rename("ComplaintCategory")
    comp_res = complaints.groupby("OrderId")["ResolutionHours"].mean().rename("AvgResolutionHours")

    df = df.merge(comp_counts, on="OrderId", how="left")
    df = df.merge(comp_refunds, on="OrderId", how="left")
    df = df.merge(comp_cats, on="OrderId", how="left")
    df = df.merge(comp_res, on="OrderId", how="left")

    df["TicketCount"] = df["TicketCount"].fillna(0).astype(int)
    df["RefundTotal"] = df["RefundTotal"].fillna(0.0)
    df["HasComplaint"] = (df["TicketCount"] > 0).astype(int)
    df["IsDelivered"] = (df["Status"].astype(str).str.lower() == "delivered").astype(int)
    df["IsCancelled"] = (df["Status"].astype(str).str.lower() == "cancelled").astype(int)
    df["Hour"] = df["OrderDateTime_dt"].dt.hour
    df["DayOfWeek"] = df["OrderDateTime_dt"].dt.dayofweek
    df["DayName"] = df["OrderDateTime_dt"].dt.day_name()
    df["IsWeekend"] = df["DayOfWeek"].isin([4, 5]).astype(int)
    df["IsEveningPeak"] = df["Hour"].between(18, 22).astype(int)
    df["IsLate45"] = np.where(df["IsDelivered"] == 1, (df["DeliveryMinutes"] > 45).astype(int), np.nan)
    df["HasPromo"] = (df["PromoDiscount"] > 0).astype(int)
    df["CommissionEGP"] = np.where(df["IsDelivered"] == 1, df["GMV"] * df["CommissionPct"].fillna(0.0), 0.0)

    feature_cols = [c for c in [
        "OrderId", "OrderDateTime", "OrderDate", "Year", "Quarter", "MonthNo", "YearMonth",
        "Hour", "DayOfWeek", "DayName", "IsWeekend", "IsEveningPeak",
        "CustomerId", "AcquisitionChannel", "AcquisitionPromoCode",
        "RestaurantId", "RestaurantName", "Type", "Cuisine", "CommissionPct",
        "ZoneId", "ZoneName", "CityName", "RiderId", "PromoCode", "HasPromo",
        "Subtotal", "Fee", "PromoDiscount", "GMV", "CommissionEGP",
        "DeliveryMinutes", "Status", "IsDelivered", "IsCancelled", "CancelReason",
        "IsLate45", "TicketCount", "HasComplaint", "ComplaintCategory", "RefundTotal", "AvgResolutionHours",
    ] if c in df.columns]
    df[feature_cols].to_csv(out_dir / "orders_eda_features.csv", index=False)

    # 1. Yearly summary
    yearly_rows = []
    for yr, grp in df.groupby("Year"):
        deliv = grp[grp["IsDelivered"] == 1]
        canc = grp[grp["IsCancelled"] == 1]
        yearly_rows.append({
            "Year": int(yr),
            "TotalOrders": int(len(grp)),
            "DeliveredOrders": int(len(deliv)),
            "CancelledOrders": int(len(canc)),
            "CancelRatePct": round(len(canc) / len(grp) * 100, 2),
            "GMV_All": round(float(grp["GMV"].sum()), 2),
            "GMV_Delivered": round(float(deliv["GMV"].sum()), 2),
            "Commission_EGP": round(float(grp["CommissionEGP"].sum()), 2),
            "AvgDeliveryMin": round(float(deliv["DeliveryMinutes"].mean()), 2),
            "MedianDeliveryMin": round(float(deliv["DeliveryMinutes"].median()), 1),
            "LateRatePct": round(float(deliv["IsLate45"].mean() * 100), 2),
            "ComplaintTickets": int(grp["TicketCount"].sum()),
            "ComplaintRatePct": round(float(grp["HasComplaint"].mean() * 100), 2),
            "Refund_EGP": round(float(grp["RefundTotal"].sum()), 2),
        })
    yearly_df = pd.DataFrame(yearly_rows).sort_values("Year")
    yearly_df.to_csv(summaries_dir / "eda_yearly_summary.csv", index=False)

    # 2. City summary
    city_rows = []
    for city, grp in df.groupby("CityName"):
        deliv = grp[grp["IsDelivered"] == 1]
        canc = grp[grp["IsCancelled"] == 1]
        city_rows.append({
            "CityName": city,
            "TotalOrders": int(len(grp)),
            "DeliveredOrders": int(len(deliv)),
            "CancelledOrders": int(len(canc)),
            "CancelRatePct": round(len(canc) / len(grp) * 100, 2),
            "GMV_Delivered": round(float(deliv["GMV"].sum()), 2),
            "AvgDeliveryMin": round(float(deliv["DeliveryMinutes"].mean()), 2),
            "LateRatePct": round(float(deliv["IsLate45"].mean() * 100), 2),
            "ComplaintTickets": int(grp["TicketCount"].sum()),
            "ComplaintRatePct": round(float(grp["HasComplaint"].mean() * 100), 2),
            "Refund_EGP": round(float(grp["RefundTotal"].sum()), 2),
        })
    city_df = pd.DataFrame(city_rows).sort_values("TotalOrders", ascending=False)
    city_df.to_csv(summaries_dir / "eda_city_summary.csv", index=False)

    # 3. Zone summary
    zone_rows = []
    for (city, zone), grp in df.groupby(["CityName", "ZoneName"]):
        deliv = grp[grp["IsDelivered"] == 1]
        canc = grp[grp["IsCancelled"] == 1]
        zone_rows.append({
            "CityName": city,
            "ZoneName": zone,
            "TotalOrders": int(len(grp)),
            "DeliveredOrders": int(len(deliv)),
            "CancelRatePct": round(len(canc) / len(grp) * 100, 2),
            "AvgDeliveryMin": round(float(deliv["DeliveryMinutes"].mean()), 2),
            "LateRatePct": round(float(deliv["IsLate45"].mean() * 100), 2),
            "ComplaintRatePct": round(float(grp["HasComplaint"].mean() * 100), 2),
            "Refund_EGP": round(float(grp["RefundTotal"].sum()), 2),
        })
    zone_df = pd.DataFrame(zone_rows).sort_values(["CityName", "TotalOrders"], ascending=[True, False])
    zone_df.to_csv(summaries_dir / "eda_zone_summary.csv", index=False)

    # 4. Restaurant type summary
    total_delivered_all = int(df["IsDelivered"].sum())
    rtype_rows = []
    for rtype, grp in df.groupby("Type"):
        deliv = grp[grp["IsDelivered"] == 1]
        rtype_rows.append({
            "Type": rtype,
            "DeliveredOrders": int(len(deliv)),
            "ShareDeliveredPct": round(len(deliv) / total_delivered_all * 100, 2),
            "GMV_Delivered": round(float(deliv["GMV"].sum()), 2),
            "AvgDeliveryMin": round(float(deliv["DeliveryMinutes"].mean()), 2),
            "LateRatePct": round(float(deliv["IsLate45"].mean() * 100), 2),
            "ComplaintTickets": int(grp["TicketCount"].sum()),
            "ComplaintRatePct": round(float(deliv["HasComplaint"].mean() * 100), 2),
            "Refund_EGP": round(float(grp["RefundTotal"].sum()), 2),
        })
    rtype_df = pd.DataFrame(rtype_rows).sort_values("ComplaintTickets", ascending=False)
    rtype_df.to_csv(summaries_dir / "eda_restaurant_type_summary.csv", index=False)

    # 5. Complaint categories summary
    cat_rows = []
    total_tickets = len(complaints)
    for cat, grp in complaints.groupby("Category"):
        cat_rows.append({
            "Category": cat,
            "Tickets": int(len(grp)),
            "SharePct": round(len(grp) / total_tickets * 100, 2),
            "TotalRefund_EGP": round(float(grp[refund_col].sum()), 2),
            "MeanRefund_EGP": round(float(grp[refund_col].mean()), 2),
            "MedianRefund_EGP": round(float(grp[refund_col].median()), 2),
            "AvgResolutionHours": round(float(grp["ResolutionHours"].mean()), 2),
            "MedianResolutionHours": round(float(grp["ResolutionHours"].median()), 2),
        })
    cat_df = pd.DataFrame(cat_rows).sort_values("Tickets", ascending=False)
    cat_df.to_csv(summaries_dir / "eda_complaint_categories.csv", index=False)

    # 6. Cancellation reasons summary
    canc_all = df[df["IsCancelled"] == 1].copy()
    canc_all["CancelReason"] = canc_all["CancelReason"].fillna("Unspecified")
    canc_rows = []
    for reason, grp in canc_all.groupby("CancelReason"):
        canc_rows.append({
            "CancelReason": reason,
            "CancelledOrders": int(len(grp)),
            "SharePct": round(len(grp) / len(canc_all) * 100, 2),
            "LostGMV_EGP": round(float(grp["GMV"].sum()), 2),
        })
    canc_df = pd.DataFrame(canc_rows).sort_values("CancelledOrders", ascending=False)
    canc_df.to_csv(summaries_dir / "eda_cancellation_reasons.csv", index=False)

    # 7. Regenerate charts
    plt.style.use("seaborn-v0_8-whitegrid")
    delivered_all = df[df["IsDelivered"] == 1]

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Talabaty EDA Overview (2023 - 2025)", fontsize=14, fontweight="bold")

    axes[0, 0].bar(yearly_df["Year"].astype(str), yearly_df["DeliveredOrders"], label="Delivered", color="#2b5c8f")
    axes[0, 0].bar(yearly_df["Year"].astype(str), yearly_df["CancelledOrders"], bottom=yearly_df["DeliveredOrders"], label="Cancelled", color="#d95f02")
    axes[0, 0].set_title("Annual Orders (Delivered vs Cancelled)")
    axes[0, 0].set_ylabel("Orders")
    axes[0, 0].legend()

    x_c = np.arange(len(city_df))
    axes[0, 1].bar(x_c - 0.18, city_df["LateRatePct"], width=0.36, label="Late % (>45m)", color="#e7298a")
    axes[0, 1].bar(x_c + 0.18, city_df["ComplaintRatePct"], width=0.36, label="Complaint Rate %", color="#7570b3")
    axes[0, 1].set_xticks(x_c)
    axes[0, 1].set_xticklabels(city_df["CityName"])
    axes[0, 1].set_title("Late Delivery % vs Complaint Rate % by City")
    axes[0, 1].set_ylabel("Percentage (%)")
    axes[0, 1].legend()

    axes[1, 0].bar(rtype_df["Type"], rtype_df["ComplaintTickets"], color=["#d95f02", "#1b9e77", "#7570b3"])
    axes[1, 0].set_title("Complaint Tickets by Restaurant Type")
    axes[1, 0].set_ylabel("Tickets")

    axes[1, 1].hist(delivered_all["DeliveryMinutes"].dropna(), bins=35, color="#1b9e77", edgecolor="white")
    axes[1, 1].axvline(45, color="red", linestyle="--", linewidth=1.8, label="Late Cutoff (45 min)")
    axes[1, 1].set_title("Delivery Minutes Distribution (Delivered Orders)")
    axes[1, 1].set_xlabel("Minutes")
    axes[1, 1].set_ylabel("Orders")
    axes[1, 1].legend()

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(charts_dir / "eda_overview_charts.png", dpi=150)
    plt.close()

    fig, axes = plt.subplots(1, 2, figsize=(15, 5.5))
    fig.suptitle("Hourly Order Volume, Late % & Complaint Categories", fontsize=14, fontweight="bold")

    hourly = df.groupby("Hour", as_index=False).agg(
        Orders=("OrderId", "count"),
        LatePct=("IsLate45", lambda s: float(s.mean() * 100)),
    ).sort_values("Hour")

    ax1 = axes[0]
    ax1.bar(hourly["Hour"], hourly["Orders"], color="#4a7bb7", alpha=0.85)
    ax1.set_xlabel("Hour of Day (0 - 23)")
    ax1.set_ylabel("Orders", color="#4a7bb7")
    ax1.set_title("Orders & Late % by Hour of Day")

    ax2 = ax1.twinx()
    ax2.plot(hourly["Hour"], hourly["LatePct"], color="#d95f02", marker="o", linewidth=2)
    ax2.set_ylabel("Late % (>45m)", color="#d95f02")

    cat_plot = cat_df.sort_values("Tickets", ascending=True)
    axes[1].barh(cat_plot["Category"], cat_plot["Tickets"], color="#8da0cb")
    axes[1].set_title("Complaint Tickets by Category")
    axes[1].set_xlabel("Tickets")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(charts_dir / "eda_hourly_and_complaints.png", dpi=150)
    plt.close()

    print("Orders total:", len(df))
    print("Delivered:", int(df["IsDelivered"].sum()), "| Cancelled:", int(df["IsCancelled"].sum()))
    print("Late (>45 min) rate %:", round(float(df["IsLate45"].mean() * 100), 2))
    print("Complaints total:", len(complaints), "| Total refund EGP:", round(float(complaints[refund_col].sum()), 2))
    print("Saved orders_eda_features.csv, summaries/*.csv, and charts/*.png successfully.")


if __name__ == "__main__":
    main()
