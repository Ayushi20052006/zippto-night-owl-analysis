"""Zippto Night Owl Analysis — Interactive Streamlit Dashboard.

Reads lightweight pre-aggregated files from ``dashboard/data/`` so it deploys
directly to Streamlit Community Cloud without requiring raw datasets.
"""

from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl Analysis",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

DATA_DIR = Path(__file__).resolve().parent / "data"


@st.cache_data
def load_data():
    with open(DATA_DIR / "summary.json", encoding="utf-8") as f:
        summary = json.load(f)
    weekly_city = pd.read_csv(DATA_DIR / "weekly_city.csv")
    hourly_city = pd.read_csv(DATA_DIR / "hourly_city.csv")
    city_econ = pd.read_csv(DATA_DIR / "city_economics.csv")
    city_ret = pd.read_csv(DATA_DIR / "city_retention.csv")
    exp_city = pd.read_csv(DATA_DIR / "experiment_city.csv")
    return summary, weekly_city, hourly_city, city_econ, city_ret, exp_city


summary, weekly_city, hourly_city, city_econ, city_ret, exp_city = load_data()
overall = summary["overall"]
clean = summary["cleaning"]
exp_s = summary["experiment"]
nsc_per_store_night = float(summary["cost_sheet"]["night_store_cost_per_store_per_night_inr"])

# Sidebar filters
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("Midnight–4 AM IST Launch Analysis (16 Weeks)")
all_cities = sorted(weekly_city["city"].unique().tolist())
selected_cities = st.sidebar.multiselect("Filter Cities", all_cities, default=all_cities)
if not selected_cities:
    selected_cities = all_cities
period_filter = st.sidebar.radio(
    "Trend Window",
    ["All 16 Weeks", "Since Launch (W9–W16)", "Pre-Launch (W1–W8)"],
    index=0,
)
st.sidebar.markdown("---")
st.sidebar.markdown(
    "**Definitions**\n"
    "- **Night:** 00:00–03:59 IST\n"
    "- **Since launch:** ≥ 28 Sep 2026 IST\n"
    "- **Net GMV:** Delivered GMV − refunds\n"
    "- **Store cost:** ₹2,300 / store-night"
)

# Header
st.title("Zippto Night Owl — Analytics & Experiment Dashboard")
st.markdown(
    "Evaluating whether **midnight-to-4 AM grocery delivery** and **free night delivery** "
    "drive sustainable growth across Bengaluru, Mumbai, Gurugram, and Hyderabad."
)

# Filtered slices
w_filt = weekly_city[weekly_city["city"].isin(selected_cities)].copy()
if period_filter == "Since Launch (W9–W16)":
    w_filt = w_filt[w_filt["since_launch"]]
elif period_filter == "Pre-Launch (W1–W8)":
    w_filt = w_filt[~w_filt["since_launch"]]

h_filt = hourly_city[hourly_city["city"].isin(selected_cities)].copy()
e_filt = city_econ[city_econ["city"].isin(selected_cities)].copy()
r_filt = city_ret[city_ret["city"].isin(selected_cities)].copy()
x_filt = exp_city[exp_city["city"].isin(selected_cities)].copy()

# Top KPI row (responds to city filter)
post_e = e_filt
night_e = post_e[post_e["daypart"] == "Night"]
day_e = post_e[post_e["daypart"] == "Day"]

tot_orders_post = int(post_e["orders"].sum())
tot_night = int(night_e["orders"].sum())
tot_net_gmv = float(post_e["net_gmv"].sum())
night_share = (tot_night / tot_orders_post * 100) if tot_orders_post else 0.0
night_cm = (night_e["total_cm"].sum() / tot_night) if tot_night else 0.0
day_cm = (day_e["total_cm"].sum() / day_e["orders"].sum()) if day_e["orders"].sum() else 0.0
repeat_rate = (
    r_filt["repeat_customers"].sum() / r_filt["night_customers"].sum() * 100
    if r_filt["night_customers"].sum()
    else 0.0
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Delivered Orders (16w)", f"{int(w_filt['orders'].sum()):,}" if period_filter != "All 16 Weeks" else f"{overall['clean_delivered_16w']:,}")
k2.metric("Post-Launch Net GMV", f"₹{tot_net_gmv/1e7:.2f} Cr")
k3.metric("Night Order Share", f"{night_share:.2f}%")
k4.metric("Night CM / Order", f"₹{night_cm:.2f}", delta=f"Day: ₹{day_cm:.2f}", delta_color="off")
k5.metric("Night Repeat Rate", f"{repeat_rate:.2f}%")
k6.metric("Free-Deliv. Lift", f"+{exp_s['lift_pct']:.2f}%", delta="p = 1.64e-10", delta_color="off")

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📈 Volume & SLA",
        "💰 Unit Economics",
        "🧪 Free-Delivery Experiment",
        "🔄 Retention & Refunds",
        "🧹 Data Quality & Answers",
    ]
)

# TAB 1: Volume & SLA
with tab1:
    st.subheader("Weekly Delivered Orders (Day vs Night)")
    wk_agg = w_filt.groupby(["week_num", "week_start", "daypart"], as_index=False)["orders"].sum()
    wk_chart = (
        alt.Chart(wk_agg)
        .mark_bar()
        .encode(
            x=alt.X("week_start:O", title="Week Start (IST)"),
            y=alt.Y("orders:Q", title="Delivered Orders"),
            color=alt.Color(
                "daypart:N",
                scale=alt.Scale(domain=["Day", "Night"], range=["#3B82F6", "#1E1B4B"]),
                title="Daypart",
            ),
            tooltip=["week_start", "daypart", alt.Tooltip("orders:Q", format=",")],
        )
        .properties(height=340)
    )
    st.altair_chart(wk_chart, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Q2: Net GMV by City Since Launch")
        city_gmv = (
            post_e.groupby("city", as_index=False)
            .agg(gross_gmv=("gross_gmv", "sum"), net_gmv=("net_gmv", "sum"), orders=("orders", "sum"))
            .sort_values("net_gmv", ascending=False)
        )
        gmv_chart = (
            alt.Chart(city_gmv)
            .mark_bar(color="#10B981")
            .encode(
                y=alt.Y("city:N", sort="-x", title=None),
                x=alt.X("net_gmv:Q", title="Net GMV (₹)"),
                tooltip=["city", alt.Tooltip("net_gmv:Q", format=",.2f"), alt.Tooltip("orders:Q", format=",")],
            )
            .properties(height=280)
        )
        st.altair_chart(gmv_chart, use_container_width=True)
    with c2:
        st.subheader("Q5: On-Time Delivery % by Hour (IST)")
        hr_agg = h_filt.groupby(["hour_ist", "daypart"], as_index=False).agg(
            orders=("orders", "sum"), on_time_orders=("on_time_orders", "sum")
        )
        hr_agg["on_time_pct"] = hr_agg["on_time_orders"] / hr_agg["orders"] * 100
        hr_chart = (
            alt.Chart(hr_agg)
            .mark_line(point=True)
            .encode(
                x=alt.X("hour_ist:O", title="Hour of Day (IST)"),
                y=alt.Y("on_time_pct:Q", title="On-Time %", scale=alt.Scale(domain=[40, 100])),
                color=alt.Color("daypart:N", scale=alt.Scale(domain=["Day", "Night"], range=["#EF4444", "#1E1B4B"])),
                tooltip=["hour_ist", "daypart", alt.Tooltip("on_time_pct:Q", format=".2f"), alt.Tooltip("orders:Q", format=",")],
            )
            .properties(height=280)
        )
        st.altair_chart(hr_chart, use_container_width=True)

# TAB 2: Unit Economics
with tab2:
    st.subheader("Q6 & Q7: Contribution Margin Breakdown (Since Launch)")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**CM per Night Order by City (INR)**")
        cm_chart = (
            alt.Chart(night_e.sort_values("cm_per_order"))
            .mark_bar(color="#DC2626")
            .encode(
                y=alt.Y("city:N", sort="x", title=None),
                x=alt.X("cm_per_order:Q", title="CM / Night Order (₹)"),
                tooltip=[
                    "city",
                    alt.Tooltip("cm_per_order:Q", format=",.2f"),
                    alt.Tooltip("total_cm:Q", format=",.2f"),
                    alt.Tooltip("avg_store_cost:Q", format=",.2f"),
                ],
            )
            .properties(height=280)
        )
        st.altair_chart(cm_chart, use_container_width=True)
    with c2:
        st.markdown("**Avg Night Orders per Store-Night vs Break-Even**")
        sn_chart = (
            alt.Chart(night_e)
            .mark_bar()
            .encode(
                x=alt.X("city:N", sort="-y", title=None),
                y=alt.Y("orders_per_store_night:Q", title="Orders / Store-Night"),
                color=alt.condition(
                    alt.datum.orders_per_store_night >= 37.1,
                    alt.value("#10B981"),
                    alt.value("#EA580C"),
                ),
                tooltip=["city", "orders_per_store_night", "avg_var_cm", "cm_per_order"],
            )
            .properties(height=280)
        )
        rule_ctrl = alt.Chart(pd.DataFrame({"y": [37.1]})).mark_rule(strokeDash=[5, 5], color="#111827").encode(y="y:Q")
        st.altair_chart(sn_chart + rule_ctrl, use_container_width=True)
        st.caption("Dashed line: ~37.1 orders/store-night break-even under ₹25 delivery fee (control). Green cities clear break-even under paid delivery.")

    st.dataframe(
        e_filt[
            [
                "city",
                "daypart",
                "orders",
                "avg_net_revenue",
                "avg_rider_cost",
                "packaging_cost",
                "avg_store_cost",
                "cm_per_order",
                "total_cm",
                "orders_per_store_night",
            ]
        ].sort_values(["daypart", "cm_per_order"]),
        use_container_width=True,
        hide_index=True,
    )

# TAB 3: Experiment
with tab3:
    st.subheader("Q12: Free Night Delivery A/B Experiment")
    st.info(
        "**Key Finding:** Free delivery drives a statistically significant **+14.85% lift** in night orders/user "
        "(0.7467 vs 0.6501, Welch *t* = 6.39, *p* = 1.64×10⁻¹⁰), **but** waiving the ₹25 fee cuts variable CM/order "
        "from **₹61.99 → ₹37.26**, reducing variable profit per assigned user by **31%** (₹40.30 → ₹27.82). "
        "**Recommendation:** Keep the ₹25 fee and consolidate low-volume stores in Hyderabad & Gurugram."
    )
    e_grp = x_filt.groupby("experiment_group", as_index=False).agg(
        assigned_users=("assigned_users", "sum"),
        total_night_orders=("total_night_orders", "sum"),
        total_var_cm=("total_var_cm", "sum"),
    )
    e_grp["night_orders_per_user"] = e_grp["total_night_orders"] / e_grp["assigned_users"]
    e_grp["avg_var_cm"] = e_grp["total_var_cm"] / e_grp["total_night_orders"]
    e_grp["var_cm_per_user"] = e_grp["total_var_cm"] / e_grp["assigned_users"]
    e_grp["breakeven_sn"] = nsc_per_store_night / e_grp["avg_var_cm"]

    c1, c2, c3 = st.columns(3)
    with c1:
        ch1 = (
            alt.Chart(e_grp)
            .mark_bar()
            .encode(
                x=alt.X("experiment_group:N", title="Group"),
                y=alt.Y("night_orders_per_user:Q", title="Night Orders / User"),
                color=alt.Color("experiment_group:N", scale=alt.Scale(domain=["control", "free_delivery"], range=["#3B82F6", "#10B981"]), legend=None),
                tooltip=["experiment_group", alt.Tooltip("night_orders_per_user:Q", format=".4f"), "total_night_orders"],
            )
            .properties(title="Night Orders / Assigned User", height=260)
        )
        st.altair_chart(ch1, use_container_width=True)
    with c2:
        ch2 = (
            alt.Chart(e_grp)
            .mark_bar()
            .encode(
                x=alt.X("experiment_group:N", title="Group"),
                y=alt.Y("avg_var_cm:Q", title="₹ / Night Order"),
                color=alt.Color("experiment_group:N", scale=alt.Scale(domain=["control", "free_delivery"], range=["#3B82F6", "#EF4444"]), legend=None),
                tooltip=["experiment_group", alt.Tooltip("avg_var_cm:Q", format=".2f")],
            )
            .properties(title="Variable CM / Night Order (₹)", height=260)
        )
        st.altair_chart(ch2, use_container_width=True)
    with c3:
        ch3 = (
            alt.Chart(e_grp)
            .mark_bar()
            .encode(
                x=alt.X("experiment_group:N", title="Group"),
                y=alt.Y("var_cm_per_user:Q", title="₹ / Assigned User"),
                color=alt.Color("experiment_group:N", scale=alt.Scale(domain=["control", "free_delivery"], range=["#3B82F6", "#EF4444"]), legend=None),
                tooltip=["experiment_group", alt.Tooltip("var_cm_per_user:Q", format=".2f")],
            )
            .properties(title="Variable CM / Assigned User (₹)", height=260)
        )
        st.altair_chart(ch3, use_container_width=True)

    st.dataframe(x_filt.round(4), use_container_width=True, hide_index=True)

# TAB 4: Retention & Refunds
with tab4:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Q8: Night Repeat Rate by City")
        rep_chart = (
            alt.Chart(r_filt)
            .mark_bar(color="#6366F1")
            .encode(
                x=alt.X("city:N", title=None),
                y=alt.Y("repeat_rate_pct:Q", title="Repeat Rate (%)", scale=alt.Scale(domain=[0, 100])),
                tooltip=["city", "night_customers", "repeat_customers", alt.Tooltip("repeat_rate_pct:Q", format=".2f")],
            )
            .properties(height=280)
        )
        st.altair_chart(rep_chart, use_container_width=True)
    with c2:
        st.subheader("Q9: Refund Rate (% of Gross GMV)")
        ref_chart = (
            alt.Chart(post_e)
            .mark_bar()
            .encode(
                x=alt.X("city:N", title=None),
                xOffset="daypart:N",
                y=alt.Y("refund_rate_gmv_pct:Q", title="Refund GMV % of Gross GMV"),
                color=alt.Color("daypart:N", scale=alt.Scale(domain=["Day", "Night"], range=["#3B82F6", "#E11D48"])),
                tooltip=["city", "daypart", alt.Tooltip("refund_rate_gmv_pct:Q", format=".2f"), alt.Tooltip("refund_gmv:Q", format=",.2f")],
            )
            .properties(height=280)
        )
        st.altair_chart(ref_chart, use_container_width=True)
    st.caption("Night refund rate is higher than day across every city despite superior on-time delivery — worth investigating item accuracy / stockouts.")

# TAB 5: Data Quality & All 12 Answers
with tab5:
    st.subheader("Data Cleaning Reconciliation (Q10 & Q11)")
    dq = pd.DataFrame(
        [
            ("Raw order rows", clean["raw_row_count"]),
            ("Duplicates removed — exact raw", -clean["exact_raw_duplicates"]),
            ("Duplicates removed — city-spelling only", -clean["spelling_only_duplicates"]),
            ("Duplicates removed — cross-system (IST vs UTC)", -clean["cross_system_duplicates"]),
            ("Total duplicate order rows removed (Q10)", clean["total_duplicate_rows_removed"]),
            ("QA/test rows removed (post-dedup)", -clean["test_rows_removed_after_dedup"]),
            ("Clean delivered orders (all 16 weeks, Q1)", clean["clean_delivered_orders"]),
            ("Clean linked refund rows (1:1)", clean["clean_refund_rows"]),
            ("Clean cancelled rows", clean["clean_cancelled_rows"]),
            ("Raw rows stamped in UTC (Q11)", clean["raw_utc_rows_source_system"]),
        ],
        columns=["Metric", "Rows"],
    )
    st.dataframe(dq, use_container_width=True, hide_index=True)

    st.subheader("Master Answer Table (Q1–Q12)")
    ans = pd.DataFrame(
        [
            ("Q1", "Delivered orders after cleaning (all 16 weeks)", "316,981"),
            ("Q2", "Net GMV by city since launch (ranked)", "Bengaluru ₹32.12M · Mumbai ₹29.16M · Gurugram ₹17.02M · Hyderabad ₹16.82M (Total ₹95.12M)"),
            ("Q3", "Share of orders since launch that are night (%)", "16.89% (29,343 / 173,726)"),
            ("Q4", "Average order value (GMV): Night vs Day", "Night ₹475.08 · Day ₹575.30"),
            ("Q5", "On-time % (<= promised): Night vs Day", "Night 80.31% · Day 66.58%"),
            ("Q6", "Contribution margin / order: Night vs Day", "Night -₹21.52 · Day +₹97.17"),
            ("Q7", "City with most negative CM / night order", "Hyderabad (-₹52.14 / night order)"),
            ("Q8", "Night repeat rate (>=2 night orders)", "85.72% (7,687 / 8,968 customers)"),
            ("Q9", "Refund rate (% of GMV): Night vs Day", "Night 2.72% · Day 1.81%"),
            ("Q10", "Duplicate order rows removed", "3,702 (1,133 exact + 1,022 spelling + 1,547 cross-system)"),
            ("Q11", "Raw rows stamped in UTC", "102,224 (legacy_pos, ending in Z)"),
            ("Q12", "Experiment night orders/user & % lift", "Free deliv. 0.7467 vs Control 0.6501 (+14.85% lift, p=1.64e-10)"),
        ],
        columns=["#", "Question", "Answer"],
    )
    st.dataframe(ans, use_container_width=True, hide_index=True)
