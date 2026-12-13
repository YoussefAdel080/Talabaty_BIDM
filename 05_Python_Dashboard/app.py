# -*- coding: utf-8 -*-
"""
Talabaty - Interactive Dashboard (Streamlit + Plotly)
Reads the SQLite data warehouse (warehouse.db) and the Data Mining outputs.

Run:   streamlit run app.py
"""
import inspect
import itertools
import os
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Light orange theme: written once next to the app (Streamlit reads it when launched from this folder)
try:
    _cfg = Path(__file__).resolve().parent / ".streamlit" / "config.toml"
    if not _cfg.exists():
        _cfg.parent.mkdir(exist_ok=True)
        _cfg.write_text(
            '[theme]\nbase = "light"\nprimaryColor = "#FF6900"\nbackgroundColor = "#FFF6EE"\n'
            'secondaryBackgroundColor = "#FFE3CF"\ntextColor = "#2D2D2D"\n', encoding="utf-8")
except OSError:
    pass

# --------------------------------------------------------------------------- #
# Page setup & theme (same palette as the Power BI report "Talabaty Orange")
# --------------------------------------------------------------------------- #
st.set_page_config(page_title="Talabaty Dashboard", page_icon="🛵", layout="wide")

ORANGE, CHARCOAL, GREEN, RED, GREY = "#FF6900", "#2D2D2D", "#1E8E3E", "#D32F2F", "#8A8580"
COLORS = [ORANGE, CHARCOAL, "#FFB27A", GREY, GREEN, RED]
px.defaults.color_discrete_sequence = COLORS
px.defaults.template = "plotly_white"

st.markdown(
    f"""
    <style>
    .stApp {{ background: #FFF6EE; color: {CHARCOAL}; }}
    [data-testid="stHeader"] {{ background: transparent; }}
    [data-testid="stSidebar"] {{ background: #FFE3CF; border-right: 4px solid {ORANGE}; }}
    [data-testid="stSidebar"] h1 {{ color: {ORANGE}; font-weight: 800; }}
    h2, h3 {{ color: #E65A00 !important; }}
    .hero {{ background: linear-gradient(135deg, #FF6900 0%, #FF8F3D 100%); color: #fff;
             padding: 18px 26px; border-radius: 16px; margin-bottom: 14px;
             box-shadow: 0 4px 14px rgba(255,105,0,0.35); }}
    .hero-title {{ font-size: 2rem; font-weight: 800; line-height: 1.2; }}
    .hero-sub {{ font-size: 0.92rem; opacity: 0.95; margin-top: 4px; }}
    [data-testid="stMetric"] {{
        background: #FFFFFF; border: 1px solid #FFD3B0; border-left: 6px solid {ORANGE};
        border-radius: 12px; padding: 10px 14px; box-shadow: 0 2px 6px rgba(255,105,0,0.12);
    }}
    [data-testid="stMetricValue"] {{ color: {ORANGE}; font-weight: 800; }}
    [data-testid="stMetricLabel"] p {{ color: {CHARCOAL}; font-weight: 600; }}
    [data-testid="stPlotlyChart"] {{ background: #FFFFFF; border: 1px solid #FFD3B0;
        border-radius: 12px; padding: 6px; box-shadow: 0 2px 6px rgba(255,105,0,0.10); }}
    span[data-baseweb="tag"] {{ background-color: {ORANGE} !important; color: #fff !important; }}
    hr {{ border-color: #FFD3B0; }}
    </style>
    """,
    unsafe_allow_html=True,
)

LATE_MIN = 45  # a delivery is "late" above this many minutes (project KPI definition)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_HAS_WIDTH = "width" in inspect.signature(st.plotly_chart).parameters
_fig_id = itertools.count()


def show(fig, height=340):
    """Render a Plotly figure with the common layout."""
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10),
                      title_font_size=15, title_font_color="#E65A00", legend_title_text="",
                      paper_bgcolor="white", plot_bgcolor="white", font_color=CHARCOAL)
    key = f"fig{next(_fig_id)}"
    if _HAS_WIDTH:
        st.plotly_chart(fig, width="stretch", key=key, theme=None)
    else:
        st.plotly_chart(fig, use_container_width=True, key=key, theme=None)


def table(df, **kw):
    try:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    except Exception:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)


def money(x):
    if abs(x) >= 1e6:
        return f"{x / 1e6:,.2f}M"
    if abs(x) >= 1e3:
        return f"{x / 1e3:,.0f}K"
    return f"{x:,.0f}"


# --------------------------------------------------------------------------- #
# Locating files (works from the BIDM package or when files are copied locally)
# --------------------------------------------------------------------------- #
HERE = Path(__file__).resolve().parent


def locate(filename, env=None):
    if env and os.environ.get(env) and Path(os.environ[env]).is_file():
        return Path(os.environ[env])
    for base in (HERE, HERE / "data", HERE.parent):
        if (base / filename).is_file():
            return base / filename
    for base in (HERE.parent, HERE):
        try:
            for p in base.rglob(filename):
                return p
        except OSError:
            pass
    return None


DB_PATH = locate("warehouse.db", "TALABATY_DB")
if DB_PATH is None:
    st.error("warehouse.db was not found.")
    typed = st.text_input("Paste the full path to warehouse.db, then press Enter:")
    if typed and Path(typed.strip('"')).is_file():
        DB_PATH = Path(typed.strip('"'))
    else:
        st.info("Tip: put warehouse.db next to app.py, or set the TALABATY_DB environment variable.")
        st.stop()


# --------------------------------------------------------------------------- #
# Data loading (read-only) + derived columns
# --------------------------------------------------------------------------- #
@st.cache_resource(show_spinner="Loading the Talabaty warehouse ...")
def load_data(db_path: str):
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)

    o = pd.read_sql(
        """
        SELECT o.OrderId, o.OrderDateTime, o.CustomerId, o.RestaurantId, o.ZoneId,
               o.PromoCode, o.Subtotal, o.Fee, o.PromoDiscount, o.DeliveryMinutes,
               o.Status, o.CancelReason,
               z.ZoneName, z.CityName,
               r.RestaurantName, r.Type AS RestType, r.Cuisine, r.CommissionPct,
               c.AcquisitionPromoCode AS AcqPromo
        FROM FactOrders o
        JOIN DimZone z       ON z.ZoneId = o.ZoneId
        JOIN DimRestaurant r ON r.RestaurantId = o.RestaurantId
        JOIN DimCustomer c   ON c.CustomerId = o.CustomerId
        """,
        con, parse_dates=["OrderDateTime"])
    o["AcqPromo"] = o["AcqPromo"].fillna("None")
    o["Year"] = o.OrderDateTime.dt.year
    o["Month"] = o.OrderDateTime.dt.month
    o["YearMonth"] = o.OrderDateTime.dt.strftime("%Y-%m")
    o["Quarter"] = o.Year.astype(str) + "-Q" + ((o.Month - 1) // 3 + 1).astype(str)
    o["Hour"] = o.OrderDateTime.dt.hour
    # Peak as defined in the project brief: Thursday/Friday from 19:00
    o["PeakLabel"] = np.where(o.OrderDateTime.dt.dayofweek.isin([3, 4]) & (o.Hour >= 19),
                              "Peak", "Off Peak")
    o["Delivered"] = o.Status == "Delivered"
    o["Cancelled"] = (~o.Delivered).astype(int)
    o["Late"] = (o.Delivered & (o.DeliveryMinutes > LATE_MIN)).astype(int)
    o["GMV"] = o.Subtotal + o.Fee - o.PromoDiscount
    o["Commission"] = o.Subtotal * o.CommissionPct

    cp = pd.read_sql(
        "SELECT TicketId, OrderId, CreatedAt, ResolvedAt, Category, RefundEgp FROM FactComplaints",
        con, parse_dates=["CreatedAt", "ResolvedAt"])
    cp = cp.merge(o[["OrderId", "Year", "YearMonth", "CityName", "ZoneName", "RestaurantId",
                     "RestaurantName", "RestType", "AcqPromo", "PeakLabel"]],
                  on="OrderId", how="left")
    cp["CreatedYM"] = cp.CreatedAt.dt.strftime("%Y-%m")
    cp["ResolvedYM"] = cp.ResolvedAt.dt.strftime("%Y-%m")

    cu = pd.read_sql(
        """SELECT c.CustomerId, c.SignupDate, c.CityName, z.ZoneName,
                  c.AcquisitionPromoCode AS AcqPromo, c.Reordered60D
           FROM DimCustomer c JOIN DimZone z ON z.ZoneId = c.ZoneId""",
        con, parse_dates=["SignupDate"])
    cu["AcqPromo"] = cu["AcqPromo"].fillna("None")
    cu["Year"] = cu.SignupDate.dt.year
    cu["YearMonth"] = cu.SignupDate.dt.strftime("%Y-%m")

    tg = pd.read_sql("SELECT * FROM RefTargets", con)
    tg = tg.melt(id_vars=["Year", "CityName"], var_name="Mon", value_name="Target")
    tg["MonthNo"] = tg.Mon.map({m: i + 1 for i, m in enumerate(MONTHS)})
    tg["YearMonth"] = tg.Year.astype(str) + "-" + tg.MonthNo.astype(str).str.zfill(2)
    tg["Quarter"] = tg.Year.astype(str) + "-Q" + ((tg.MonthNo - 1) // 3 + 1).astype(str)

    mg = pd.read_sql("SELECT * FROM RefManagers", con)
    con.close()
    return o, cp, cu, tg, mg


ORD, CMP, CUS, TARGETS, MANAGERS = load_data(str(DB_PATH))
YEARS = sorted(ORD.Year.unique().tolist())

# --------------------------------------------------------------------------- #
# Sidebar: navigation + dynamic filters
# --------------------------------------------------------------------------- #
st.sidebar.title("🛵 Talabaty")
PAGES = ["📊 Business overview", "🚚 Delivery speed", "🔁 Customer retention",
         "🍽️ Restaurant detail", "💡 Insights (2025)", "🤖 Data mining"]
page = st.sidebar.radio("Page", PAGES, label_visibility="collapsed")
st.sidebar.markdown("---")
st.sidebar.subheader("Filters")

# Row-level security demo: a manager only sees the cities in his scope
MANAGERS["label"] = MANAGERS.ManagerName + " (" + MANAGERS.ScopeValue + ")"
mgr_label = st.sidebar.selectbox("Viewing as", MANAGERS.sort_values("Scope").label.tolist(),
                                 help="Simulates row-level security by city manager (RefManagers).")
mgr = MANAGERS[MANAGERS.label == mgr_label].iloc[0]
all_cities = sorted(ORD.CityName.unique())
allowed_cities = all_cities if mgr.Scope == "All" else [mgr.ScopeValue]

sel_years = st.sidebar.multiselect("Year", YEARS, default=[max(YEARS)]) or YEARS
sel_cities = st.sidebar.multiselect("City", allowed_cities, default=allowed_cities) or allowed_cities
zone_opts = sorted(ORD[ORD.CityName.isin(sel_cities)].ZoneName.unique())
sel_zones = st.sidebar.multiselect("Zone", zone_opts, default=zone_opts) or zone_opts
promo_opts = sorted(ORD.AcqPromo.unique())
sel_promos = st.sidebar.multiselect("Acquisition promo", promo_opts, default=promo_opts) or promo_opts
type_opts = sorted(ORD.RestType.unique())
sel_types = st.sidebar.multiselect("Restaurant type", type_opts, default=type_opts) or type_opts
sel_peak = st.sidebar.radio("Peak", ["All", "Peak", "Off Peak"], horizontal=True,
                            help="Peak = Thursday/Friday from 19:00 (project brief).")

with st.sidebar.expander("KPI definitions"):
    st.markdown(
        "- **GMV** = Subtotal + Fee - PromoDiscount (delivered orders)\n"
        "- **Net Revenue** = commission = Subtotal x CommissionPct (delivered)\n"
        f"- **Late %** = delivered orders with DeliveryMinutes > {LATE_MIN}\n"
        "- **Cancellation %** = cancelled / all orders\n"
        "- **Complaint rate** = tickets / delivered orders\n"
        "- **Peak** = Thursday/Friday from 19:00\n"
        "- **Reorder 60d** = customer flag from the warehouse")

F = dict(years=sel_years, cities=sel_cities, zones=sel_zones, promos=sel_promos,
         types=sel_types, peak=sel_peak)


def apply(df, f, years="sel", skip=()):
    """Filter a dataframe with the sidebar selections (skip = filters to ignore)."""
    yrs = f["years"] if years == "sel" else years
    m = np.ones(len(df), dtype=bool)

    def need(col, vals, key):
        nonlocal m
        if key in skip or vals is None or col not in df.columns:
            return
        m &= df[col].isin(vals).to_numpy()

    need("Year", yrs, "year")
    need("CityName", f["cities"], "city")
    need("ZoneName", f["zones"], "zone")
    need("AcqPromo", f["promos"], "promo")
    need("PeakLabel", None if f["peak"] == "All" else [f["peak"]], "peak")
    need("RestType", f["types"], "type")
    return df[m]


def stats(o, c):
    d = o[o.Delivered]
    nd, n = len(d), len(o)
    return dict(orders=n, delivered=nd, gmv=d.GMV.sum(), net=d.Commission.sum(),
                aov=d.GMV.mean() if nd else 0.0,
                cancel=100 * o.Cancelled.mean() if n else 0.0,
                late=100 * d.Late.mean() if nd else 0.0,
                avgmin=d.DeliveryMinutes.mean() if nd else 0.0,
                complaints=len(c), crate=100 * len(c) / nd if nd else 0.0,
                refunds=c.RefundEgp.sum())


def prev_year(f):
    """Previous-year stats when exactly one year is selected, else None."""
    if len(f["years"]) == 1 and (f["years"][0] - 1) in YEARS:
        py = [f["years"][0] - 1]
        return stats(apply(ORD, f, py), apply(CMP, f, py))
    return None


O = apply(ORD, F)
C = apply(CMP, F)
CUR = stats(O, C)
PREV = prev_year(F)
if CUR["orders"] == 0:
    st.warning("No orders match the current filters.")
    st.stop()


def d_pct(k):
    if PREV and PREV[k]:
        return f"{(CUR[k] / PREV[k] - 1) * 100:+.1f}% YoY"
    return None


def d_pts(k):
    if PREV:
        return f"{CUR[k] - PREV[k]:+.1f} pts vs LY"
    return None


def d_min(k):
    if PREV:
        return f"{CUR[k] - PREV[k]:+.1f} min vs LY"
    return None


_sub = (f"Viewing as <b>{mgr.ManagerName}</b> &nbsp;·&nbsp; Years: {', '.join(map(str, sorted(F['years'])))}"
        f" &nbsp;·&nbsp; {len(O):,} orders in the current selection"
        + ("" if PREV else " &nbsp;·&nbsp; (select a single year to see YoY deltas)"))
st.markdown(f'<div class="hero"><div class="hero-title">{page}</div><div class="hero-sub">{_sub}</div></div>',
            unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Page 1 - Business overview
# --------------------------------------------------------------------------- #
def page_overview():
    c = st.columns(5)
    c[0].metric("GMV (EGP)", money(CUR["gmv"]), d_pct("gmv"))
    c[1].metric("Net revenue (EGP)", money(CUR["net"]), d_pct("net"))
    c[2].metric("Delivered orders", f"{CUR['delivered']:,}", d_pct("delivered"))
    c[3].metric("Late delivery %", f"{CUR['late']:.1f}%", d_pts("late"), delta_color="inverse")
    c[4].metric("Complaint rate %", f"{CUR['crate']:.1f}%", d_pts("crate"), delta_color="inverse")
    c = st.columns(5)
    c[0].metric("Total orders", f"{CUR['orders']:,}", d_pct("orders"))
    c[1].metric("Avg order value", f"{CUR['aov']:,.0f} EGP")
    c[2].metric("Cancellation %", f"{CUR['cancel']:.1f}%", d_pts("cancel"), delta_color="inverse")
    c[3].metric("Refunds (EGP)", money(CUR["refunds"]), d_pct("refunds"), delta_color="inverse")
    c[4].metric("Avg delivery (min)", f"{CUR['avgmin']:.1f}", d_min("avgmin"), delta_color="inverse")

    # GMV vs target (targets are per city, so zone/promo/peak/type filters are ignored here)
    G = apply(ORD, F, skip=("zone", "promo", "peak", "type"))
    G = G[G.Delivered]
    T = TARGETS[TARGETS.Year.isin(F["years"]) & TARGETS.CityName.isin(F["cities"])]
    left, right = st.columns(2)
    with left:
        gm = G.groupby("YearMonth").GMV.sum().rename_axis("YearMonth")
        tm = T.groupby("YearMonth").Target.sum().rename_axis("YearMonth")
        m = pd.concat([gm.rename("GMV"), tm.rename("Target")], axis=1).reset_index()
        m = m[m.Target.notna()].sort_values("YearMonth")
        if m.empty:
            st.info("Monthly targets exist for 2024-2025 only.")
        else:
            fig = go.Figure()
            fig.add_scatter(x=m.YearMonth, y=m.GMV, name="GMV", mode="lines+markers",
                            line=dict(color=ORANGE, width=3))
            fig.add_scatter(x=m.YearMonth, y=m.Target, name="Target", mode="lines",
                            line=dict(color=CHARCOAL, dash="dash"))
            fig.update_layout(title="GMV vs target (city/year filters only)")
            show(fig)
    with right:
        gq = G.groupby(["CityName", "Quarter"]).GMV.sum()
        tq = T.groupby(["CityName", "Quarter"]).Target.sum()
        ach = (gq / tq * 100).dropna().unstack("Quarter")
        if ach.empty:
            st.info("No target data for this selection.")
        else:
            fig = go.Figure(go.Heatmap(
                z=ach.values, x=ach.columns, y=ach.index, zmin=60, zmax=140, zmid=100,
                colorscale="RdYlGn", text=np.round(ach.values), texttemplate="%{text:.0f}%",
                colorbar=dict(title="%")))
            fig.update_layout(title="Target achievement % by city and quarter")
            show(fig)

    left, right = st.columns(2)
    with left:
        z = (O[O.Delivered].groupby(["CityName", "ZoneName"]).GMV.sum()
             .reset_index().sort_values("GMV"))
        show(px.bar(z, x="GMV", y="ZoneName", color="CityName", orientation="h",
                    title="GMV by city and zone"))
    with right:
        A = apply(ORD, F, years=None)
        A = A[A.Delivered]
        mm = A.groupby(["Month", "Year"]).GMV.sum().unstack("Year")
        yoy = (mm / mm.shift(1, axis=1) - 1) * 100
        yoy = yoy.reset_index().melt(id_vars="Month", var_name="Year", value_name="YoY").dropna()
        yoy = yoy[yoy.Year.isin(F["years"])].copy()
        if yoy.empty:
            st.info("YoY growth needs a previous year (select 2024 or 2025).")
        else:
            yoy["Label"] = yoy.Year.astype(str) + "-" + yoy.Month.astype(int).astype(str).str.zfill(2)
            yoy["Direction"] = np.where(yoy.YoY >= 0, "Growth", "Decline")
            yoy = yoy.sort_values("Label")
            show(px.bar(yoy, x="Label", y="YoY", color="Direction",
                        color_discrete_map={"Growth": GREEN, "Decline": RED},
                        title="GMV growth vs last year, by month (%)"))


# --------------------------------------------------------------------------- #
# Page 2 - Delivery speed
# --------------------------------------------------------------------------- #
def page_delivery():
    c = st.columns(3)
    c[0].metric("Late delivery %", f"{CUR['late']:.1f}%", d_pts("late"), delta_color="inverse")
    c[1].metric("Avg delivery minutes", f"{CUR['avgmin']:.1f}", d_min("avgmin"), delta_color="inverse")
    c[2].metric("Cancellation rate %", f"{CUR['cancel']:.1f}%", d_pts("cancel"), delta_color="inverse")

    D = O[O.Delivered]
    left, right = st.columns(2)
    with left:
        piv = D.pivot_table(index="ZoneName", columns="Hour", values="Late", aggfunc="mean") * 100
        cnt = D.pivot_table(index="ZoneName", columns="Hour", values="OrderId", aggfunc="count")
        piv = piv.where(cnt.reindex_like(piv) >= 10)
        fig = go.Figure(go.Heatmap(z=piv.values, x=piv.columns, y=piv.index,
                                   colorscale=[[0, "#FFF3E8"], [1, RED]], zmin=0,
                                   colorbar=dict(title="Late %")))
        fig.update_layout(title="Late delivery % by zone and hour (cells with 10+ orders)",
                          xaxis_title="Hour of day")
        show(fig, 380)
    with right:
        cz = (O.groupby("ZoneName").Cancelled.mean() * 100).sort_values().reset_index()
        cz.columns = ["ZoneName", "Cancellation %"]
        show(px.bar(cz, x="Cancellation %", y="ZoneName", orientation="h",
                    title="Cancellation rate by zone (%)"), 380)

    left, right = st.columns(2)
    with left:
        op = C.groupby("CreatedYM").size().rename_axis("Month")
        rs = C.dropna(subset=["ResolvedYM"]).groupby("ResolvedYM").size().rename_axis("Month")
        mm = pd.concat([op.rename("Opened"), rs.rename("Resolved")], axis=1).fillna(0)
        mm = mm.reset_index().melt(id_vars="Month", var_name="Type", value_name="Complaints")
        show(px.bar(mm.sort_values("Month"), x="Month", y="Complaints", color="Type",
                    barmode="group", color_discrete_sequence=[ORANGE, CHARCOAL],
                    title="Complaints opened vs resolved by month"))
    with right:
        A = apply(ORD, F, skip=("peak",))
        A = A[A.Delivered]
        g = (A.groupby(["YearMonth", "PeakLabel"]).Late.mean() * 100).reset_index()
        show(px.line(g.sort_values("YearMonth"), x="YearMonth", y="Late", color="PeakLabel",
                     markers=True, labels={"Late": "Late %"},
                     title="Late % by month: peak (Thu/Fri 19:00+) vs off-peak"))

    cr = O[~O.Delivered].CancelReason.value_counts().reset_index()
    cr.columns = ["Reason", "Orders"]
    if not cr.empty:
        show(px.bar(cr, x="Orders", y="Reason", orientation="h", title="Cancellation reasons"), 260)


# --------------------------------------------------------------------------- #
# Page 3 - Customer retention
# --------------------------------------------------------------------------- #
def page_retention():
    U = apply(CUS, F)
    excl = st.checkbox("Exclude customers acquired after 1 Nov 2025 (their 60-day window is incomplete)")
    Ur = U[U.SignupDate < "2025-11-01"] if excl else U
    prevU = None
    if len(F["years"]) == 1 and (F["years"][0] - 1) in YEARS:
        prevU = apply(CUS, F, [F["years"][0] - 1])

    c = st.columns(3)
    c[0].metric("New customers", f"{len(U):,}",
                f"{(len(U) / len(prevU) - 1) * 100:+.1f}% YoY" if prevU is not None and len(prevU) else None)
    rr = 100 * Ur.Reordered60D.mean() if len(Ur) else 0
    c[1].metric("Reorder rate 60d %", f"{rr:.1f}%")
    c[2].metric("Refunds (EGP)", money(CUR["refunds"]), d_pct("refunds"), delta_color="inverse")

    left, right = st.columns(2)
    with left:
        b = (Ur.groupby("AcqPromo").Reordered60D.mean() * 100).sort_values().reset_index()
        b.columns = ["AcqPromo", "Reorder 60d %"]
        show(px.bar(b, x="Reorder 60d %", y="AcqPromo", orientation="h",
                    title="60-day reorder rate by acquisition promo"))
    with right:
        n = U.groupby(["YearMonth", "AcqPromo"]).size().reset_index(name="New customers")
        show(px.bar(n.sort_values("YearMonth"), x="YearMonth", y="New customers",
                    color="AcqPromo", title="New customers by month and promo"))

    T0 = apply(ORD, F, skip=("type",))
    C0 = apply(CMP, F, skip=("type",))
    dl = T0[T0.Delivered].groupby("RestType").size()
    cc = C0.groupby("RestType").size()
    ct = (cc / dl * 100).dropna().sort_values().reset_index()
    ct.columns = ["RestType", "Complaint rate %"]
    left, right = st.columns([1, 2])
    with left:
        show(px.bar(ct, x="Complaint rate %", y="RestType", orientation="h",
                    title="Complaint rate by restaurant type"), 360)
    with right:
        st.markdown("**Restaurants ranked by complaint rate (1 = worst)**")
        table(restaurant_rank(T0, C0), height=330)


def restaurant_rank(Oo, Cc):
    d = Oo[Oo.Delivered]
    g = (d.groupby(["RestaurantId", "RestaurantName", "RestType", "Cuisine"])
         .agg(Orders=("OrderId", "size"), GMV=("GMV", "sum")).reset_index())
    cc = Cc.groupby("RestaurantId").agg(Complaints=("TicketId", "size"), Refunds=("RefundEgp", "sum"))
    g = g.merge(cc, on="RestaurantId", how="left").fillna({"Complaints": 0, "Refunds": 0})
    g["Complaint rate %"] = (100 * g.Complaints / g.Orders).round(2)
    g["Rank"] = g["Complaint rate %"].rank(ascending=False, method="min").astype(int)
    g["GMV"] = g.GMV.round(0)
    g["Refunds"] = g.Refunds.round(0)
    return g.sort_values("Rank")[["Rank", "RestaurantName", "RestType", "Cuisine", "Orders",
                                  "Complaints", "Complaint rate %", "GMV", "Refunds"]]


# --------------------------------------------------------------------------- #
# Page 4 - Restaurant detail (drill-through)
# --------------------------------------------------------------------------- #
def page_restaurant():
    O2 = apply(ORD, F, skip=("zone", "type"))
    C2 = apply(CMP, F, skip=("zone", "type"))
    rk = restaurant_rank(O2, C2)
    if rk.empty:
        st.info("No restaurants in the current selection.")
        return
    names = rk.RestaurantName.tolist()
    pick = st.selectbox("Restaurant (sorted worst complaint rate first)", names)
    row = rk[rk.RestaurantName == pick].iloc[0]
    Or = O2[(O2.RestaurantName == pick)]
    Cr = C2[C2.RestaurantName == pick]
    company = 100 * len(C2) / max(O2.Delivered.sum(), 1)

    c = st.columns(5)
    c[0].metric("GMV (EGP)", money(row.GMV))
    c[1].metric("Delivered orders", f"{int(row.Orders):,}")
    c[2].metric("Complaint rate %", f"{row['Complaint rate %']:.2f}%",
                f"{row['Complaint rate %'] - company:+.2f} pts vs company", delta_color="inverse")
    c[3].metric("Refunds (EGP)", money(row.Refunds), delta_color="inverse")
    c[4].metric("Complaint rank (1 = worst)", f"{int(row.Rank)} / {len(rk)}")

    left, right = st.columns(2)
    with left:
        t = Or[Or.Delivered].groupby("YearMonth").size().reset_index(name="Orders")
        show(px.line(t.sort_values("YearMonth"), x="YearMonth", y="Orders", markers=True,
                     title="Orders per month"))
    with right:
        k = Cr.Category.value_counts().reset_index()
        k.columns = ["Category", "Complaints"]
        if k.empty:
            st.info("No complaints for this restaurant in the selection.")
        else:
            show(px.bar(k, x="Complaints", y="Category", orientation="h",
                        title="Complaints by category"))
    info = Or.iloc[0]
    st.markdown(f"**Type:** {info.RestType} · **Cuisine:** {info.Cuisine} · "
                f"**Commission:** {info.CommissionPct:.0%} · **Zone:** {info.ZoneName} ({info.CityName})")


# --------------------------------------------------------------------------- #
# Page 5 - Insights (fixed to 2025, same as the Power BI Insights page)
# --------------------------------------------------------------------------- #
def page_insights():
    st.info("This page is fixed to **2025** and to the whole company (sidebar filters do not apply), "
            "exactly like the Insights page of the Power BI report.")
    Y = ORD[(ORD.Year == 2025) & ORD.Delivered]
    # customers acquired after 1 Nov 2025 have an incomplete 60-day window, so they are excluded
    U = CUS[(CUS.Year == 2025) & (CUS.SignupDate < "2025-11-01")]
    CY = CMP[CMP.Year == 2025]

    st.subheader("1. FREEDEL25 bought customers who don't come back")
    fr = 100 * U[U.AcqPromo == "FREEDEL25"].Reordered60D.mean()
    ot = 100 * U[U.AcqPromo != "FREEDEL25"].Reordered60D.mean()
    st.caption("Customers acquired in 2025 up to 31 Oct (later ones have not had 60 days to reorder yet).")
    c = st.columns([1, 1, 2])
    c[0].metric("FREEDEL25 reorder 60d", f"{fr:.1f}%")
    c[1].metric("Everyone else", f"{ot:.1f}%")
    with c[2]:
        b = (U.groupby("AcqPromo").Reordered60D.mean() * 100).sort_values().reset_index()
        b.columns = ["AcqPromo", "Reorder 60d %"]
        show(px.bar(b, x="Reorder 60d %", y="AcqPromo", orientation="h", color="AcqPromo",
                    color_discrete_map={"FREEDEL25": RED}), 220)
    st.success("**Decision:** don't rerun FREEDEL25 as is; pilot free delivery on the 2nd order and "
               "scale it if the 60-day reorder rate reaches 50%.")

    st.subheader("2. Late deliveries are an Alexandria Thursday/Friday-night problem")
    P = Y[Y.PeakLabel == "Peak"]
    sg = ["Smouha", "Sidi Gaber"]
    a = 100 * P[P.ZoneName.isin(sg)].Late.mean()
    b2 = 100 * P[~P.ZoneName.isin(sg)].Late.mean()
    sh_o = 100 * len(P[P.ZoneName.isin(sg)]) / len(Y)
    sh_l = 100 * P[P.ZoneName.isin(sg)].Late.sum() / Y.Late.sum()
    c = st.columns([1, 1, 1, 2])
    c[0].metric("Smouha + Sidi Gaber late %", f"{a:.1f}%")
    c[1].metric("Other zones (same window)", f"{b2:.1f}%")
    c[2].metric("Share of orders / of late orders", f"{sh_o:.1f}% / {sh_l:.1f}%")
    with c[3]:
        z = (P.groupby("ZoneName").Late.mean() * 100).sort_values().reset_index()
        z.columns = ["ZoneName", "Late %"]
        z["Hot"] = np.where(z.ZoneName.isin(sg), "Smouha / Sidi Gaber", "Other zones")
        show(px.bar(z, x="Late %", y="ZoneName", orientation="h", color="Hot",
                    color_discrete_map={"Smouha / Sidi Gaber": RED, "Other zones": GREY},
                    title="Late % by zone, Thu/Fri after 19:00"), 340)
    st.success("**Decision:** add riders in Smouha and Sidi Gaber on Thursday/Friday evenings.")

    st.subheader("3. Cloud kitchens drive complaints and refunds")
    dl = Y.groupby("RestType").size()
    cn = CY.groupby("RestType").size()
    rate = (100 * cn / dl).dropna()
    ck = rate.get("Cloud Kitchen", np.nan)
    rs_ = rate.get("Restaurant", np.nan)
    sh_ord = 100 * dl.get("Cloud Kitchen", 0) / dl.sum()
    sh_tk = 100 * cn.get("Cloud Kitchen", 0) / cn.sum()
    c = st.columns([1, 1, 1, 2])
    c[0].metric("Cloud kitchen complaint rate", f"{ck:.1f}%")
    c[1].metric("Restaurants", f"{rs_:.1f}%")
    c[2].metric("Cloud kitchens: orders / tickets", f"{sh_ord:.0f}% / {sh_tk:.0f}%")
    with c[3]:
        r = rate.sort_values().reset_index()
        r.columns = ["RestType", "Complaint rate %"]
        show(px.bar(r, x="Complaint rate %", y="RestType", orientation="h", color="RestType",
                    color_discrete_map={"Cloud Kitchen": RED}), 240)
    st.success("**Decision:** audit the worst cloud kitchens; bringing them to the restaurant "
               "complaint rate saves an estimated ~230K EGP a year.")


# --------------------------------------------------------------------------- #
# Page 6 - Data mining results (Person 6 + Person 7 outputs)
# --------------------------------------------------------------------------- #
@st.cache_data
def read_csv(path, **kw):
    return pd.read_csv(path, encoding="utf-8-sig", **kw)


def mining_dir(sample_file):
    p = locate(sample_file)
    return p.parent if p else None


def page_mining():
    d6 = mining_dir("customer_segments_profile.csv")
    d7 = mining_dir("association_rules.csv")
    if d6 is None and d7 is None:
        st.warning("Mining output folders were not found. Keep app.py inside the BIDM package "
                   "(or copy the mining_outputs folders next to it).")
        return
    t1, t2, t3, t4, t5 = st.tabs(["Customer segments (RFM)", "Late-delivery model",
                                  "Cancellation model", "Patterns & rules", "Business summary"])
    with t1:
        if d6 is None:
            st.info("Person 6 outputs not found.")
        else:
            seg = read_csv(d6 / "customer_segments_profile.csv")
            st.caption("K-Means on Recency / Frequency / Monetary, K = 4.")
            pc, pg = [c for c in seg.columns if "Customers" in c and "%" in c][0], \
                     [c for c in seg.columns if "GMV" in c and "%" in c][0]
            fig = go.Figure([go.Bar(name="% of customers", x=seg.iloc[:, 0], y=seg[pc], marker_color=GREY),
                             go.Bar(name="% of GMV", x=seg.iloc[:, 0], y=seg[pg], marker_color=ORANGE)])
            fig.update_layout(barmode="group", title="Share of customers vs share of GMV by segment")
            left, right = st.columns(2)
            with left:
                show(fig)
            with right:
                mix = read_csv(d6 / "segments_by_acquisition_promo.csv")
                m = mix.melt(id_vars=mix.columns[0], var_name="Promo", value_name="Share")
                if m.Share.max() <= 1.0:
                    m["Share"] *= 100
                show(px.bar(m, x=mix.columns[0], y="Share", color="Promo",
                            title="Acquisition promo mix inside each segment (%)"))
            table(seg)
            ks = read_csv(d6 / "clustering_k_selection.csv")
            cols = st.columns(len(ks.columns) - 1)
            for col, name in zip(cols, ks.columns[1:]):
                with col:
                    show(px.line(ks, x=ks.columns[0], y=name, markers=True, title=name), 220)
    with t2:
        if d6 is None:
            st.info("Person 6 outputs not found.")
        else:
            st.caption(f"Target: delivery > {LATE_MIN} min. Chronological split, class-imbalance aware.")
            mc = read_csv(d6 / "late_model_comparison.csv")
            left, right = st.columns(2)
            with left:
                metric_cols = [c for c in mc.columns[1:] if "AUC" in c.upper()]
                m = mc.melt(id_vars=mc.columns[0], value_vars=metric_cols)
                show(px.bar(m, x=mc.columns[0], y="value", color="variable", barmode="group",
                            title="Model comparison"))
            with right:
                fi = read_csv(d6 / "late_feature_importance.csv", index_col=0)
                fi = fi.reset_index().iloc[:, :2]
                fi.columns = ["Feature", "Importance"]
                show(px.bar(fi.nlargest(10, "Importance").sort_values("Importance"),
                            x="Importance", y="Feature", orientation="h",
                            title="Top 10 feature importances"))
            table(mc)
            left, right = st.columns(2)
            with left:
                st.markdown("**Lift table**")
                table(read_csv(d6 / "late_lift_table.csv"))
            with right:
                st.markdown("**Ablation (what happens without time features)**")
                table(read_csv(d6 / "late_ablation.csv"))
    with t3:
        if d6 is None:
            st.info("Person 6 outputs not found.")
        else:
            st.warning("Cancellation is **not predictable** from pre-delivery order features "
                       "(ROC-AUC close to 0.5). Real-time restaurant-load data would be needed.")
            table(read_csv(d6 / "cancel_model_comparison.csv"))
            table(read_csv(d6 / "cancel_lift_table.csv"))
    with t4:
        if d7 is None:
            st.info("Person 7 outputs not found.")
        else:
            ar = read_csv(d7 / "association_rules.csv").sort_values("lift", ascending=False)
            ar["rule"] = ar.antecedent + "  ->  " + ar.consequent
            show(px.bar(ar.sort_values("lift"), x="lift", y="rule", orientation="h",
                        title="Association rules ranked by lift (lift > 1 = positive association)"), 420)
            table(ar.drop(columns="rule"))
            cpat = read_csv(d7 / "complaint_patterns.csv")
            left, right = st.columns(2)
            with left:
                show(px.bar(cpat, x="Category", y="SharePct", title="Complaint categories (% of tickets)"))
            with right:
                show(px.bar(cpat, x="Category", y="TotalRefundEGP", title="Refunds by category (EGP)"))
            cmp_ = d7 / "person6_vs_person7_comparison.csv"
            if cmp_.is_file():
                st.markdown("**Person 6 vs Person 7 - cross-check**")
                table(read_csv(cmp_))
    with t5:
        if d6 is None:
            st.info("Person 6 outputs not found.")
        else:
            table(read_csv(d6 / "business_summary.csv"))


# --------------------------------------------------------------------------- #
PAGE_FUNCS = {PAGES[0]: page_overview, PAGES[1]: page_delivery, PAGES[2]: page_retention,
              PAGES[3]: page_restaurant, PAGES[4]: page_insights, PAGES[5]: page_mining}
PAGE_FUNCS[page]()
st.markdown("---")
st.caption("Talabaty BIDM project · Data: warehouse.db (read-only) · Built with Streamlit + Plotly")
