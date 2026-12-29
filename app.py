"""Streamlit page rendering interactive charts for historical sales analysis."""

from __future__ import annotations

from pathlib import Path
import sys

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.sales_analytics import (
    InputValidationError,
    aggregate_by_category_region,
    aggregate_time_series,
    compute_kpis,
    filter_sales_data,
    load_sales_csv,
)


DEFAULT_DATA_PATH = ROOT / "data" / "historical_sales.csv"


@st.cache_data
def _load_default_sales() -> pd.DataFrame:
    return load_sales_csv(DEFAULT_DATA_PATH)


def main() -> None:
    st.set_page_config(
        page_title="Historical Sales Analysis",
        page_icon="📊",
        layout="wide",
    )

    st.title("Historical Sales Analysis Dashboard")
    st.caption(
        "Interactive revenue, profit, regional, and category breakdown (2024–2026) with CSV input validation."
    )

    st.sidebar.header("Data & Filters")
    uploaded = st.sidebar.file_uploader(
        "Upload custom sales CSV (optional)",
        type=["csv"],
        help="Required columns: order_date, region, category, units_sold, revenue, profit",
    )

    try:
        df = load_sales_csv(uploaded) if uploaded is not None else _load_default_sales()
    except InputValidationError as exc:
        st.error(f"Input Error: {exc}")
        st.stop()
        return

    min_date = df["order_date"].min().date()
    max_date = df["order_date"].max().date()
    all_regions = sorted(df["region"].unique().tolist())
    all_categories = sorted(df["category"].unique().tolist())

    date_selection = st.sidebar.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    if isinstance(date_selection, tuple) and len(date_selection) == 2:
        start_date, end_date = date_selection
    else:
        start_date, end_date = min_date, max_date

    selected_regions = st.sidebar.multiselect("Regions", options=all_regions, default=all_regions)
    selected_categories = st.sidebar.multiselect(
        "Categories", options=all_categories, default=all_categories
    )
    granularity = st.sidebar.radio("Time Granularity", options=["Monthly", "Quarterly"], horizontal=True)

    try:
        filtered_df = filter_sales_data(
            df,
            start_date=start_date,
            end_date=end_date,
            regions=selected_regions,
            categories=selected_categories,
        )
        kpis = compute_kpis(filtered_df)
        ts_df = aggregate_time_series(filtered_df, granularity=granularity)
        cat_reg_df = aggregate_by_category_region(filtered_df)
    except InputValidationError as exc:
        st.error(f"Filter Error: {exc}")
        st.stop()
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Revenue", f"${kpis.total_revenue:,.0f}")
    c2.metric("Total Profit", f"${kpis.total_profit:,.0f}")
    c3.metric("Profit Margin", f"{kpis.profit_margin_pct:.1f}%")
    c4.metric("Units Sold", f"{kpis.total_units:,}")

    ts_long = ts_df.melt(
        id_vars=["period"],
        value_vars=["revenue", "profit"],
        var_name="metric",
        value_name="amount_usd",
    )

    col_left, col_right = st.columns((1.25, 1.0))

    with col_left:
        st.subheader(f"{granularity} Revenue & Profit Trend")
        trend_chart = (
            alt.Chart(ts_long)
            .mark_line(point=True, strokeWidth=2.5)
            .encode(
                x=alt.X("period:T", title="Period"),
                y=alt.Y("amount_usd:Q", title="USD ($)", axis=alt.Axis(format="$,.0f")),
                color=alt.Color(
                    "metric:N",
                    title="Metric",
                    scale=alt.Scale(domain=["revenue", "profit"], range=["#2563eb", "#10b981"]),
                ),
                tooltip=[
                    alt.Tooltip("period:T", title="Period"),
                    alt.Tooltip("metric:N", title="Metric"),
                    alt.Tooltip("amount_usd:Q", title="Amount", format="$,.2f"),
                ],
            )
            .properties(height=360)
            .interactive()
        )
        st.altair_chart(trend_chart, width="stretch")

    with col_right:
        st.subheader("Revenue by Category & Region")
        bar_chart = (
            alt.Chart(cat_reg_df)
            .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("category:N", title="Category", sort="-y"),
                y=alt.Y("revenue:Q", title="Revenue ($)", axis=alt.Axis(format="$,.0f")),
                color=alt.Color("region:N", title="Region"),
                tooltip=[
                    alt.Tooltip("category:N", title="Category"),
                    alt.Tooltip("region:N", title="Region"),
                    alt.Tooltip("revenue:Q", title="Revenue", format="$,.2f"),
                    alt.Tooltip("profit:Q", title="Profit", format="$,.2f"),
                    alt.Tooltip("units_sold:Q", title="Units", format=","),
                ],
            )
            .properties(height=360)
            .interactive()
        )
        st.altair_chart(bar_chart, width="stretch")

    st.subheader("Regional & Category Breakdown")
    st.dataframe(
        cat_reg_df.assign(
            margin_pct=(cat_reg_df["profit"] / cat_reg_df["revenue"] * 100.0).round(2)
        ),
        width="stretch",
        hide_index=True,
    )


if __name__ == "__main__":
    main()
