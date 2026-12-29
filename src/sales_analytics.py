"""Validation, filtering, and aggregation logic for historical sales analysis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import IO, Any, Dict, Sequence, Tuple

import numpy as np
import pandas as pd


REQUIRED_COLUMNS: Tuple[str, ...] = (
    "order_date",
    "region",
    "category",
    "units_sold",
    "revenue",
    "profit",
)


class InputValidationError(ValueError):
    """Raised when sales CSV inputs or dashboard filter selections are invalid."""


@dataclass
class SalesKPIs:
    """Top-line historical sales metrics."""

    records: int
    total_revenue: float
    total_profit: float
    total_units: int
    profit_margin_pct: float


def generate_sample_sales_dataset(
    start_month: str = "2024-01-01",
    months: int = 36,
    random_state: int = 42,
) -> pd.DataFrame:
    """Generate a realistic 3-year monthly historical sales dataset across regions and categories."""
    rng = np.random.default_rng(random_state)
    month_starts = pd.date_range(start_month, periods=months, freq="MS")
    regions = ["North", "South", "East", "West"]
    categories = ["Cloud", "Analytics", "Hardware", "Services"]

    region_mult = {"North": 1.15, "South": 0.92, "East": 1.25, "West": 1.08}
    cat_base = {"Cloud": 28_000, "Analytics": 21_000, "Hardware": 17_500, "Services": 14_000}
    cat_margin = {"Cloud": 0.34, "Analytics": 0.38, "Hardware": 0.18, "Services": 0.29}

    rows = []
    for m_idx, dt in enumerate(month_starts):
        trend = 1.0 + 0.014 * m_idx
        seasonal = 1.0 + 0.18 * np.sin(2.0 * np.pi * (dt.month - 1) / 12.0 - 0.6)
        q4_boost = 1.22 if dt.month in (11, 12) else 1.0
        for reg in regions:
            for cat in categories:
                rev = (
                    cat_base[cat]
                    * region_mult[reg]
                    * trend
                    * seasonal
                    * q4_boost
                    * rng.uniform(0.90, 1.12)
                )
                margin = cat_margin[cat] + rng.uniform(-0.03, 0.03)
                profit = rev * margin
                units = int(max(10, round(rev / rng.uniform(180.0, 320.0))))
                rows.append(
                    {
                        "order_date": dt.strftime("%Y-%m-%d"),
                        "region": reg,
                        "category": cat,
                        "units_sold": units,
                        "revenue": round(float(rev), 2),
                        "profit": round(float(profit), 2),
                    }
                )
    return pd.DataFrame(rows)


def validate_sales_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Validate required schema, dates, and numeric bounds on a sales DataFrame."""
    if df.empty:
        raise InputValidationError(
            "Sales dataset is empty (0 rows). Provide a CSV with at least one sales record."
        )

    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise InputValidationError(
            f"Missing required column(s): {missing}. Expected columns: {list(REQUIRED_COLUMNS)}."
        )

    out = df.copy()
    parsed_dates = pd.to_datetime(out["order_date"], format="mixed", errors="coerce")
    if parsed_dates.isna().any():
        bad = out.loc[parsed_dates.isna(), "order_date"].astype(str).head(3).tolist()
        raise InputValidationError(
            f"Invalid date(s) in 'order_date': {bad}. Expected YYYY-MM-DD dates."
        )
    out["order_date"] = parsed_dates

    for text_col in ("region", "category"):
        if out[text_col].isna().any() or (out[text_col].astype(str).str.strip() == "").any():
            raise InputValidationError(
                f"Column '{text_col}' contains empty or missing values."
            )
        out[text_col] = out[text_col].astype(str).str.strip()

    for num_col in ("units_sold", "revenue", "profit"):
        if not pd.api.types.is_numeric_dtype(out[num_col]):
            raise InputValidationError(
                f"Column '{num_col}' must be numeric (found dtype={out[num_col].dtype})."
            )
        if out[num_col].isna().any():
            raise InputValidationError(
                f"Column '{num_col}' contains missing values."
            )

    if (out["units_sold"] < 0).any() or (out["revenue"] < 0).any():
        raise InputValidationError(
            "'units_sold' and 'revenue' cannot contain negative values."
        )

    return out.sort_values("order_date").reset_index(drop=True)


def load_sales_csv(source: str | Path | IO[bytes] | IO[str]) -> pd.DataFrame:
    """Load and validate a sales CSV from a file path or uploaded buffer."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            raise InputValidationError(f"Sales CSV file not found: '{path}'.")
        if not path.is_file():
            raise InputValidationError(f"Path is not a file: '{path}'.")
        if path.suffix.lower() != ".csv":
            raise InputValidationError(
                f"Unsupported file extension '{path.suffix or '(none)'}'. Expected a '.csv' file."
            )

    try:
        raw_df = pd.read_csv(source)
    except pd.errors.EmptyDataError as exc:
        raise InputValidationError("Uploaded/input CSV file is empty.") from exc
    except Exception as exc:
        raise InputValidationError(f"Unable to parse CSV input: {exc}") from exc

    return validate_sales_dataframe(raw_df)


def filter_sales_data(
    df: pd.DataFrame,
    start_date: date | pd.Timestamp,
    end_date: date | pd.Timestamp,
    regions: Sequence[str],
    categories: Sequence[str],
) -> pd.DataFrame:
    """Validate dashboard filter inputs and return matching sales rows."""
    start_ts = pd.Timestamp(start_date)
    end_ts = pd.Timestamp(end_date)
    if start_ts > end_ts:
        raise InputValidationError(
            f"Invalid date range: start date ({start_ts.date()}) is after end date ({end_ts.date()})."
        )
    if not regions:
        raise InputValidationError("Select at least one region to render historical sales charts.")
    if not categories:
        raise InputValidationError("Select at least one category to render historical sales charts.")

    filtered = df[
        (df["order_date"] >= start_ts)
        & (df["order_date"] <= end_ts)
        & (df["region"].isin(regions))
        & (df["category"].isin(categories))
    ].copy()

    if filtered.empty:
        raise InputValidationError(
            "No sales records match the current date, region, and category filters. Broaden your selection."
        )
    return filtered


def compute_kpis(df: pd.DataFrame) -> SalesKPIs:
    """Compute top-line revenue, profit, units, and margin KPIs."""
    total_rev = float(df["revenue"].sum())
    total_prof = float(df["profit"].sum())
    total_units = int(df["units_sold"].sum())
    margin_pct = (total_prof / total_rev * 100.0) if total_rev > 0 else 0.0
    return SalesKPIs(
        records=len(df),
        total_revenue=total_rev,
        total_profit=total_prof,
        total_units=total_units,
        profit_margin_pct=margin_pct,
    )


def aggregate_time_series(df: pd.DataFrame, granularity: str = "Monthly") -> pd.DataFrame:
    """Aggregate revenue and profit by Month or Quarter."""
    if granularity not in ("Monthly", "Quarterly"):
        raise InputValidationError(
            f"Invalid granularity '{granularity}'. Expected 'Monthly' or 'Quarterly'."
        )
    freq = "MS" if granularity == "Monthly" else "QS"
    grouped = (
        df.assign(period=df["order_date"].dt.to_period("M" if freq == "MS" else "Q").dt.to_timestamp())
        .groupby("period", as_index=False)[["revenue", "profit", "units_sold"]]
        .sum()
        .sort_values("period")
    )
    return grouped


def aggregate_by_category_region(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate revenue and profit across category and region."""
    return (
        df.groupby(["category", "region"], as_index=False)[["revenue", "profit", "units_sold"]]
        .sum()
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
