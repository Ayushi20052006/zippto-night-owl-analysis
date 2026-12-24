"""Reusable data cleaning pipeline for the Zippto Night Owl dataset (v1.1).

Applies the cleaning rules required by ``questions.md``:
1. Standardize city spellings to canonical names: Bengaluru, Mumbai, Gurugram, Hyderabad.
2. Convert ``legacy_pos`` UTC timestamps (ending in ``Z``) to IST (Asia/Kolkata, tz-naive)
   and parse ``app`` timestamps directly as IST.
3. Deduplicate orders across exact raw duplicates, city-spelling duplicates, and
   cross-system (``app`` IST vs ``legacy_pos`` UTC) duplicates by ``order_id``.
4. Remove QA/test orders (``is_test == True`` / ``customer_id == 'C_TEST_QA'``).
5. Separate ``DELIVERED``, ``REFUNDED``, and ``CANCELLED`` rows, linking each
   refund row (``<order_id>-R``) back to its parent delivered order's ``order_id``
   and timestamp so "since launch" filters apply consistently by order placement time.
6. Derive time features (``hour_ist``, ``date_ist``, ``is_night``, ``since_launch``).

Outputs saved to ``data/processed/``:
- ``orders_cleaned.csv``: all deduplicated, non-test order rows (DELIVERED, REFUNDED, CANCELLED)
- ``delivered_orders.csv``: delivered orders only (with linked refund columns)
- ``refunds_linked.csv``: refund rows linked to their parent delivered order
- ``cleaning_summary.json``: audit metrics for traceability
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw" / "1797833337810-zippto_night_owl_v1.1"
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

LAUNCH_TIMESTAMP_IST = pd.Timestamp("2026-09-28 00:00:00")

CITY_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def load_raw_orders(raw_dir: Path = DEFAULT_RAW_DIR) -> pd.DataFrame:
    """Load raw orders.csv from the dataset directory."""
    return pd.read_csv(raw_dir / "orders.csv")


def standardize_cities(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize messy city spellings into canonical names."""
    out = df.copy()
    mapped = out["city"].astype(str).str.strip().str.lower().map(CITY_MAP)
    if mapped.isna().any():
        unmapped = sorted(out.loc[mapped.isna(), "city"].unique().tolist())
        raise ValueError(f"Unmapped city values encountered: {unmapped}")
    out["city_raw"] = out["city"]
    out["city"] = mapped
    return out


def convert_timestamps_to_ist(df: pd.DataFrame) -> pd.DataFrame:
    """Convert created_at to IST (tz-naive Timestamp).

    ``legacy_pos`` rows are stamped in UTC (with trailing ``Z``);
    ``app`` rows are already stamped in IST.
    """
    out = df.copy()
    is_utc = out["source_system"] == "legacy_pos"
    out["is_utc_raw"] = is_utc

    ts_ist = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns]")
    ts_ist.loc[is_utc] = (
        pd.to_datetime(out.loc[is_utc, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    ts_ist.loc[~is_utc] = pd.to_datetime(out.loc[~is_utc, "created_at"])

    if ts_ist.isna().any():
        raise ValueError("Failed to parse one or more created_at timestamps.")

    out["created_at_ist"] = ts_ist
    return out


def clean_orders(
    raw_orders: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run full cleaning pipeline and return cleaned frames plus audit summary."""
    raw_row_count = int(len(raw_orders))
    exact_raw_duplicates = int(raw_orders.duplicated().sum())
    raw_utc_rows = int((raw_orders["source_system"] == "legacy_pos").sum())
    raw_utc_z_rows = int(raw_orders["created_at"].astype(str).str.endswith("Z").sum())
    raw_test_rows = int(raw_orders["is_test"].sum())
    raw_city_variants = int(raw_orders["city"].nunique())

    # 1. Standardize cities and convert timestamps to IST before deduplicating
    #    so cross-system and city-spelling duplicates can be verified cleanly.
    df = standardize_cities(raw_orders)
    df = convert_timestamps_to_ist(df)

    # Audit breakdown of duplicates
    norm_cols_no_source = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "created_at_ist",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test",
    ]
    same_system_norm_dupes = int(df.duplicated(subset=norm_cols_no_source + ["source_system"]).sum())
    spelling_only_dupes = same_system_norm_dupes - exact_raw_duplicates
    all_norm_dupes = int(df.duplicated(subset=norm_cols_no_source).sum())
    cross_system_dupes = all_norm_dupes - same_system_norm_dupes
    order_id_dupes = int(df.duplicated(subset=["order_id"]).sum())

    if order_id_dupes != all_norm_dupes:
        raise ValueError(
            f"Found conflicting duplicate order_ids: order_id_dupes={order_id_dupes}, "
            f"all_norm_dupes={all_norm_dupes}"
        )

    # 2. Deduplicate (prefer 'app' row deterministically when duplicate exists)
    df = df.sort_values(by=["order_id", "source_system"], kind="mergesort")
    dedup_df = df.drop_duplicates(subset=["order_id"], keep="first").copy()
    duplicates_removed = raw_row_count - int(len(dedup_df))

    # 3. Remove test/QA orders
    test_rows_removed_after_dedup = int(dedup_df["is_test"].sum())
    clean_df = dedup_df.loc[~dedup_df["is_test"]].copy()

    # 4. Derive canonical time flags
    clean_df["hour_ist"] = clean_df["created_at_ist"].dt.hour
    clean_df["date_ist"] = clean_df["created_at_ist"].dt.normalize()
    clean_df["is_night"] = clean_df["hour_ist"] < 4  # 00:00-03:59:59 IST
    clean_df["since_launch"] = clean_df["created_at_ist"] >= LAUNCH_TIMESTAMP_IST

    # Drop temporary raw helper columns from exported tables (keep city_raw? drop to stay tidy)
    export_cols = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "created_at_ist",
        "date_ist",
        "hour_ist",
        "is_night",
        "since_launch",
        "source_system",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test",
    ]
    clean_df = clean_df[export_cols].reset_index(drop=True)

    # 5. Split DELIVERED vs REFUNDED and link refunds to parent delivered orders
    delivered = clean_df.loc[clean_df["status"] == "DELIVERED"].copy()
    refunds = clean_df.loc[clean_df["status"] == "REFUNDED"].copy()
    cancelled_count = int((clean_df["status"] == "CANCELLED").sum())

    refunds["base_order_id"] = refunds["order_id"].str.replace("-R", "", regex=False)
    parent_lookup = delivered[["order_id", "city", "created_at_ist", "is_night", "since_launch", "gmv"]].rename(
        columns={
            "order_id": "base_order_id",
            "city": "order_city",
            "created_at_ist": "order_created_at_ist",
            "is_night": "order_is_night",
            "since_launch": "order_since_launch",
            "gmv": "order_gmv",
        }
    )
    refunds_linked = refunds.merge(parent_lookup, on="base_order_id", how="left", validate="one_to_one")

    unlinked_refunds = int(refunds_linked["order_created_at_ist"].isna().sum())
    if unlinked_refunds > 0:
        raise ValueError(f"Found {unlinked_refunds} refund rows without a parent DELIVERED order.")

    # Attach refund amount (negative) and flag onto delivered_orders
    refund_agg = refunds_linked[["base_order_id", "order_id", "gmv", "created_at_ist"]].rename(
        columns={
            "base_order_id": "order_id",
            "order_id": "refund_row_id",
            "gmv": "refund_gmv",
            "created_at_ist": "refund_created_at_ist",
        }
    )
    delivered_orders = delivered.merge(refund_agg, on="order_id", how="left", validate="one_to_one")
    delivered_orders["refund_gmv"] = delivered_orders["refund_gmv"].fillna(0.0)
    delivered_orders["has_refund"] = delivered_orders["refund_row_id"].notna()
    delivered_orders["net_gmv"] = delivered_orders["gmv"] + delivered_orders["refund_gmv"]

    # Boundary check: pre-launch orders whose refund row falls on/after launch
    boundary_refunds = refunds_linked.loc[
        (~refunds_linked["order_since_launch"]) & (refunds_linked["since_launch"])
    ]

    summary: dict[str, Any] = {
        "raw_row_count": raw_row_count,
        "raw_city_variants": raw_city_variants,
        "clean_city_count": int(clean_df["city"].nunique()),
        "raw_utc_rows_source_system": raw_utc_rows,
        "raw_utc_rows_z_suffix": raw_utc_z_rows,
        "exact_raw_duplicates": exact_raw_duplicates,
        "spelling_only_duplicates": spelling_only_dupes,
        "cross_system_duplicates": cross_system_dupes,
        "total_duplicate_rows_removed": duplicates_removed,
        "raw_test_rows": raw_test_rows,
        "test_rows_removed_after_dedup": test_rows_removed_after_dedup,
        "clean_all_status_rows": int(len(clean_df)),
        "clean_delivered_orders": int(len(delivered_orders)),
        "clean_refund_rows": int(len(refunds_linked)),
        "clean_cancelled_rows": cancelled_count,
        "unlinked_refunds": unlinked_refunds,
        "delivered_date_min_ist": str(delivered_orders["created_at_ist"].min()),
        "delivered_date_max_ist": str(delivered_orders["created_at_ist"].max()),
        "post_launch_delivered_orders": int(delivered_orders["since_launch"].sum()),
        "post_launch_night_orders": int(
            (delivered_orders["since_launch"] & delivered_orders["is_night"]).sum()
        ),
        "boundary_refund_count_pre_launch_order_post_launch_ts": int(len(boundary_refunds)),
        "boundary_refund_gmv_inr": round(float(boundary_refunds["gmv"].sum()), 2),
    }

    return clean_df, delivered_orders, refunds_linked, summary


def save_processed_outputs(
    clean_df: pd.DataFrame,
    delivered_orders: pd.DataFrame,
    refunds_linked: pd.DataFrame,
    summary: dict[str, Any],
    output_dir: Path = DEFAULT_PROCESSED_DIR,
) -> None:
    """Persist cleaned datasets and audit summary to data/processed/."""
    output_dir.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(output_dir / "orders_cleaned.csv", index=False)
    delivered_orders.to_csv(output_dir / "delivered_orders.csv", index=False)
    refunds_linked.to_csv(output_dir / "refunds_linked.csv", index=False)
    with open(output_dir / "cleaning_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)


def run_pipeline(
    raw_dir: Path = DEFAULT_RAW_DIR,
    output_dir: Path = DEFAULT_PROCESSED_DIR,
) -> dict[str, Any]:
    """Execute the full end-to-end cleaning pipeline."""
    raw_orders = load_raw_orders(raw_dir)
    clean_df, delivered_orders, refunds_linked, summary = clean_orders(raw_orders)
    save_processed_outputs(clean_df, delivered_orders, refunds_linked, summary, output_dir)
    return summary


if __name__ == "__main__":
    audit = run_pipeline()
    print("=== Zippto Night Owl Cleaning Summary ===")
    print(json.dumps(audit, indent=2))
