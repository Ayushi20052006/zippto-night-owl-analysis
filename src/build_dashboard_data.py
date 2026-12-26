"""Generate lightweight, aggregated summary files for the Streamlit dashboard.

Outputs under ``dashboard/data/`` (small enough to commit safely to GitHub so
Streamlit Community Cloud can run without the gitignored raw CSV files):
- ``summary.json``: top-level KPIs, data quality audit, and experiment summary
- ``weekly_city.csv``: weekly orders, GMV, refunds, SLA by city & daypart
- ``hourly_city.csv``: post-launch hourly metrics by city
- ``city_economics.csv``: post-launch city unit economics & store-night break-even
- ``city_retention.csv``: post-launch night repeat rate by city
- ``experiment_city.csv``: A/B experiment metrics by city & experiment group
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "1797833337810-zippto_night_owl_v1.1"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUT_DIR = PROJECT_ROOT / "dashboard" / "data"


def build_dashboard_data() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    delivered = pd.read_csv(
        PROCESSED_DIR / "delivered_orders.csv",
        parse_dates=["created_at_ist", "date_ist"],
    )
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    customers = pd.read_csv(RAW_DIR / "customers.csv")
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json", encoding="utf-8") as f:
        cs = json.load(f)
    with open(PROCESSED_DIR / "cleaning_summary.json", encoding="utf-8") as f:
        clean_summary = json.load(f)

    gm = float(cs["gross_margin_on_goods"])
    pkg = float(cs["packaging_cost_per_order"])
    nsc = float(cs["night_store_cost_per_store_per_night_inr"])

    delivered = delivered.merge(rider_cost, left_on="hour_ist", right_on="hour", how="left")
    delivered["daypart"] = np.where(delivered["is_night"], "Night", "Day")
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]
    delivered["net_revenue"] = gm * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    delivered["var_cm"] = delivered["net_revenue"] - delivered["rider_cost_per_order"] - pkg

    # Week index relative to dataset start (2026-08-03, Monday)
    start_monday = pd.Timestamp("2026-08-03")
    delivered["week_num"] = ((delivered["date_ist"] - start_monday).dt.days // 7) + 1
    delivered["week_start"] = (start_monday + pd.to_timedelta((delivered["week_num"] - 1) * 7, unit="D")).dt.strftime("%Y-%m-%d")

    # 1. Weekly x City x Daypart
    weekly_city = (
        delivered.groupby(["week_num", "week_start", "since_launch", "city", "daypart"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            refund_orders=("has_refund", "sum"),
            on_time_orders=("on_time", "sum"),
            discount_sum=("discount", "sum"),
            delivery_fee_sum=("delivery_fee", "sum"),
            rider_cost_sum=("rider_cost_per_order", "sum"),
            net_revenue_sum=("net_revenue", "sum"),
            var_cm_sum=("var_cm", "sum"),
        )
    )
    weekly_city.to_csv(OUT_DIR / "weekly_city.csv", index=False)

    # 2. Post-launch hourly x city
    post = delivered.loc[delivered["since_launch"]].copy()
    hourly_city = (
        post.groupby(["city", "hour_ist", "daypart"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            on_time_orders=("on_time", "sum"),
            delivered_min_sum=("delivered_minutes", "sum"),
            promised_min_sum=("promised_minutes", "sum"),
        )
    )
    hourly_city.to_csv(OUT_DIR / "hourly_city.csv", index=False)

    # 3. City unit economics (post-launch)
    night_stores = stores.loc[stores["night_enabled"]]
    num_nights = 56
    store_cost_by_city = night_stores.groupby("city").size() * num_nights * nsc
    city_econ_rows = []
    for city, grp in post.groupby("city"):
        for dp in ("Night", "Day"):
            sub = grp.loc[grp["daypart"] == dp]
            fc = float(store_cost_by_city[city]) if dp == "Night" else 0.0
            n = int(len(sub))
            city_econ_rows.append(
                {
                    "city": city,
                    "daypart": dp,
                    "orders": n,
                    "store_nights": int(night_stores.loc[night_stores["city"] == city].shape[0] * num_nights) if dp == "Night" else 0,
                    "fixed_store_cost": round(fc, 2),
                    "gross_gmv": round(float(sub["gmv"].sum()), 2),
                    "refund_gmv": round(float(sub["refund_gmv"].sum()), 2),
                    "net_gmv": round(float(sub["net_gmv"].sum()), 2),
                    "avg_net_revenue": round(float(sub["net_revenue"].mean()), 2),
                    "avg_rider_cost": round(float(sub["rider_cost_per_order"].mean()), 2),
                    "packaging_cost": pkg,
                    "avg_store_cost": round(fc / n, 2) if n else 0.0,
                    "avg_var_cm": round(float(sub["var_cm"].mean()), 2),
                    "total_var_cm": round(float(sub["var_cm"].sum()), 2),
                    "total_cm": round(float(sub["var_cm"].sum() - fc), 2),
                    "cm_per_order": round(float((sub["var_cm"].sum() - fc) / n), 2) if n else 0.0,
                    "orders_per_store_night": round(float(n / (4 * num_nights)), 2) if dp == "Night" else 0.0,
                    "on_time_pct": round(float(sub["on_time"].mean() * 100), 2),
                    "refund_rate_gmv_pct": round(float(-sub["refund_gmv"].sum() / sub["gmv"].sum() * 100), 2),
                }
            )
    pd.DataFrame(city_econ_rows).to_csv(OUT_DIR / "city_economics.csv", index=False)

    # 4. City night repeat rate (post-launch)
    post_night = post.loc[post["is_night"]].copy()
    rep_rows = []
    for city, grp in post_night.groupby("city"):
        cc = grp.groupby("customer_id").size()
        rep_rows.append(
            {
                "city": city,
                "night_customers": int(len(cc)),
                "repeat_customers": int((cc >= 2).sum()),
                "repeat_rate_pct": round(float((cc >= 2).mean() * 100), 2),
            }
        )
    overall_cc = post_night.groupby("customer_id").size()
    pd.DataFrame(rep_rows).to_csv(OUT_DIR / "city_retention.csv", index=False)

    # 5. Experiment x city
    exp_cust = exp.merge(customers[["customer_id", "city"]], on="customer_id", how="left")
    pn_exp = post_night.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    night_cnt = pn_exp.groupby("customer_id").size().rename("night_orders")
    exp_user = exp_cust.merge(night_cnt, on="customer_id", how="left").fillna({"night_orders": 0})

    exp_rows = []
    for (city, grp_name), sub_u in exp_user.groupby(["city", "experiment_group"]):
        sub_o = pn_exp.loc[(pn_exp["city"] == city) & (pn_exp["experiment_group"] == grp_name)]
        exp_rows.append(
            {
                "city": city,
                "experiment_group": grp_name,
                "assigned_users": int(len(sub_u)),
                "active_night_users": int((sub_u["night_orders"] > 0).sum()),
                "total_night_orders": int(sub_u["night_orders"].sum()),
                "night_orders_per_user": round(float(sub_u["night_orders"].mean()), 4),
                "avg_delivery_fee": round(float(sub_o["delivery_fee"].mean()), 2),
                "avg_var_cm": round(float(sub_o["var_cm"].mean()), 2),
                "total_var_cm": round(float(sub_o["var_cm"].sum()), 2),
                "var_cm_per_assigned_user": round(float(sub_o["var_cm"].sum() / len(sub_u)), 2),
            }
        )
    pd.DataFrame(exp_rows).to_csv(OUT_DIR / "experiment_city.csv", index=False)

    # Overall Welch test stats for summary.json
    x = exp_user.loc[exp_user["experiment_group"] == "free_delivery", "night_orders"].to_numpy()
    y = exp_user.loc[exp_user["experiment_group"] == "control", "night_orders"].to_numpy()
    se = float(np.sqrt(x.var(ddof=1) / len(x) + y.var(ddof=1) / len(y)))
    t_stat = float((x.mean() - y.mean()) / se)
    p_val = float(math.erfc(abs(t_stat) / math.sqrt(2)))
    lift_pct = float((x.mean() - y.mean()) / y.mean() * 100)

    night_post_df = post.loc[post["is_night"]]
    day_post_df = post.loc[~post["is_night"]]
    total_nsc = float(store_cost_by_city.sum())

    summary = {
        "cleaning": clean_summary,
        "cost_sheet": cs,
        "overall": {
            "clean_delivered_16w": int(len(delivered)),
            "post_launch_orders": int(len(post)),
            "post_launch_net_gmv": round(float(post["net_gmv"].sum()), 2),
            "night_orders": int(len(night_post_df)),
            "day_orders": int(len(day_post_df)),
            "night_share_pct": round(float(len(night_post_df) / len(post) * 100), 2),
            "night_aov": round(float(night_post_df["gmv"].mean()), 2),
            "day_aov": round(float(day_post_df["gmv"].mean()), 2),
            "night_on_time_pct": round(float(night_post_df["on_time"].mean() * 100), 2),
            "day_on_time_pct": round(float(day_post_df["on_time"].mean() * 100), 2),
            "night_cm_per_order": round(float((night_post_df["var_cm"].sum() - total_nsc) / len(night_post_df)), 2),
            "day_cm_per_order": round(float(day_post_df["var_cm"].mean()), 2),
            "night_store_cost_total": round(total_nsc, 2),
            "night_repeat_rate_pct": round(float((overall_cc >= 2).mean() * 100), 2),
            "night_customers": int(len(overall_cc)),
            "repeat_night_customers": int((overall_cc >= 2).sum()),
            "night_refund_rate_pct": round(float(-night_post_df["refund_gmv"].sum() / night_post_df["gmv"].sum() * 100), 2),
            "day_refund_rate_pct": round(float(-day_post_df["refund_gmv"].sum() / day_post_df["gmv"].sum() * 100), 2),
        },
        "experiment": {
            "free_delivery_users": int(len(x)),
            "control_users": int(len(y)),
            "free_delivery_orders": int(x.sum()),
            "control_orders": int(y.sum()),
            "free_delivery_orders_per_user": round(float(x.mean()), 4),
            "control_orders_per_user": round(float(y.mean()), 4),
            "abs_diff": round(float(x.mean() - y.mean()), 4),
            "ci_low": round(float((x.mean() - y.mean()) - 1.96 * se), 4),
            "ci_high": round(float((x.mean() - y.mean()) + 1.96 * se), 4),
            "lift_pct": round(lift_pct, 2),
            "t_stat": round(t_stat, 2),
            "p_value": p_val,
        },
    }
    with open(OUT_DIR / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"Dashboard data written to {OUT_DIR}")


if __name__ == "__main__":
    build_dashboard_data()
