"""Automated tests for sales analytics, input validation, and Streamlit AppTest rendering."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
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


class TestStreamlitSalesDashboard(unittest.TestCase):
    """Test historical sales analytics, validation guards, and Streamlit page execution."""

    def setUp(self) -> None:
        self.df = load_sales_csv(ROOT / "data" / "historical_sales.csv")

    def test_load_and_aggregations_produce_consistent_totals(self) -> None:
        kpis = compute_kpis(self.df)
        self.assertEqual(kpis.records, 576)  # 36 months * 4 regions * 4 categories
        self.assertGreater(kpis.total_revenue, 0.0)
        self.assertGreater(kpis.profit_margin_pct, 15.0)

        monthly = aggregate_time_series(self.df, granularity="Monthly")
        quarterly = aggregate_time_series(self.df, granularity="Quarterly")
        self.assertEqual(len(monthly), 36)
        self.assertEqual(len(quarterly), 12)
        self.assertAlmostEqual(float(monthly["revenue"].sum()), kpis.total_revenue, places=2)

        breakdown = aggregate_by_category_region(self.df)
        self.assertEqual(len(breakdown), 16)

    def test_invalid_inputs_raise_clear_messages(self) -> None:
        with self.assertRaises(InputValidationError) as ctx_file:
            load_sales_csv(ROOT / "data" / "missing.csv")
        self.assertIn("not found", str(ctx_file.exception))

        with tempfile.TemporaryDirectory() as tmpdir:
            bad_csv = Path(tmpdir) / "bad_cols.csv"
            pd.DataFrame({"order_date": ["2026-01-01"], "revenue": [100.0]}).to_csv(
                bad_csv, index=False
            )
            with self.assertRaises(InputValidationError) as ctx_cols:
                load_sales_csv(bad_csv)
            self.assertIn("Missing required column", str(ctx_cols.exception))

            neg_csv = Path(tmpdir) / "neg_rev.csv"
            pd.DataFrame(
                {
                    "order_date": ["2026-01-01"],
                    "region": ["North"],
                    "category": ["Cloud"],
                    "units_sold": [10],
                    "revenue": [-50.0],
                    "profit": [10.0],
                }
            ).to_csv(neg_csv, index=False)
            with self.assertRaises(InputValidationError) as ctx_neg:
                load_sales_csv(neg_csv)
            self.assertIn("negative", str(ctx_neg.exception).lower())

        with self.assertRaises(InputValidationError) as ctx_date:
            filter_sales_data(
                self.df,
                start_date=date(2026, 6, 1),
                end_date=date(2026, 1, 1),
                regions=["North"],
                categories=["Cloud"],
            )
        self.assertIn("Invalid date range", str(ctx_date.exception))

        with self.assertRaises(InputValidationError) as ctx_reg:
            filter_sales_data(
                self.df,
                start_date=date(2024, 1, 1),
                end_date=date(2026, 12, 1),
                regions=[],
                categories=["Cloud"],
            )
        self.assertIn("at least one region", str(ctx_reg.exception))

    def test_streamlit_app_renders_kpis_and_handles_empty_filter_error(self) -> None:
        at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=15)
        self.assertFalse(at.exception, f"App raised exception: {at.exception}")
        self.assertEqual(len(at.metric), 4)
        self.assertGreaterEqual(len(at.dataframe), 1)

        # Trigger invalid empty-region filter via sidebar multiselect and verify clear st.error
        at.multiselect[0].set_value([]).run(timeout=15)
        self.assertGreaterEqual(len(at.error), 1)
        self.assertIn("at least one region", at.error[0].value)

    def test_readme_documents_design_choices_and_usage(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for token in ["Design Choices", "Altair", "streamlit run app.py", "unittest"]:
            self.assertIn(token, readme)


if __name__ == "__main__":
    unittest.main()
