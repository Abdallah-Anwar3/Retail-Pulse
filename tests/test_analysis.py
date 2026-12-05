"""Pytest checks for analysis.py (pure Pandas, no database needed)."""

import numpy as np
import pandas as pd
import pytest

from analysis import (
    correlation_matrix,
    iqr_outlier_count,
    kpis,
    monthly_revenue,
    prepare,
    probability_table,
    sales_by_country,
    statistical_summary,
    top_products,
    valid_sales,
)


@pytest.fixture
def frame():
    """Small hand-built frame: 2 UK invoices (one cancelled), 1 France invoice."""
    return pd.DataFrame(
        {
            "SaleID": [1, 2, 3, 4, 5],
            "InvoiceNo": ["1001", "1001", "C1002", "1003", "1003"],
            "StockCode": ["A", "B", "A", "C", "D"],
            "Description": ["Widget", "Gadget", "Widget", "Thing", "Other"],
            "Quantity": [2, 1, -1, 3, 1],
            "InvoiceDate": pd.to_datetime(
                ["2010-12-01", "2010-12-01", "2010-12-02", "2011-01-05", "2011-01-05"]
            ),
            "UnitPrice": [10.0, 15.0, 10.0, 5.0, 7.0],
            "CustomerID": [111, 111, 111, np.nan, 222],
            "Country": ["United Kingdom", "United Kingdom", "United Kingdom", "France", "France"],
            "Source": ["dataset"] * 5,
        }
    )


def test_prepare_flags_cancellations_and_totals(frame):
    out = prepare(frame)
    assert out["Cancelled"].tolist() == [False, False, True, False, False]
    assert out["TotalSales"].tolist() == [20.0, 15.0, -10.0, 15.0, 7.0]


def test_valid_sales_excludes_cancelled_and_nonpositive(frame):
    valid = valid_sales(prepare(frame))
    assert len(valid) == 4  # rows 1, 2, 4, 5
    assert set(valid["SaleID"]) == {1, 2, 4, 5}


def test_kpis(frame):
    result = kpis(prepare(frame))
    assert result["revenue"] == pytest.approx(20 + 15 + 15 + 7)
    assert result["orders"] == 2  # invoices 1001 and 1003
    assert result["units"] == 2 + 1 + 3 + 1
    assert result["customers"] == 2  # 111 and 222; NaN is not counted


def test_monthly_revenue_groups_by_month(frame):
    series = monthly_revenue(prepare(frame))
    assert series["2010-12"] == pytest.approx(35.0)
    assert series["2011-01"] == pytest.approx(22.0)


def test_top_products_and_countries(frame):
    prepared = prepare(frame)
    assert top_products(prepared).index[0] == "Widget"  # 20.0, top revenue
    assert sales_by_country(prepared).index[0] == "United Kingdom"


def test_statistical_summary_has_skew_and_kurtosis(frame):
    stats = statistical_summary(prepare(frame))
    for key in ("Mean Quantity", "Median Quantity", "Std Quantity",
                "Skewness Quantity", "Excess Kurtosis Quantity"):
        assert key in stats
    assert stats["Mean Quantity"] == pytest.approx((2 + 1 + 3 + 1) / 4)


def test_probability_table_complement_addition_bayes(frame):
    table = probability_table(prepare(frame), "United Kingdom")
    # 3 unique invoices; 1 cancelled; 2 are UK.
    assert table["P(Cancelled)"] == pytest.approx(1 / 3)
    assert table["P(Not Cancelled)"] == pytest.approx(1 - 1 / 3)  # complement
    p_a = table["P(Cancelled)"]
    p_b = 2 / 3  # P(United Kingdom)
    p_both = table["P(United Kingdom | Cancelled)"] * p_a
    assert table["P(Cancelled OR United Kingdom)"] == pytest.approx(p_a + p_b - p_both)  # addition
    # Bayes identity: P(A|B) * P(B) == P(B|A) * P(A).
    assert table["P(Cancelled | United Kingdom)"] * p_b == pytest.approx(p_both)


def test_iqr_outlier_count_known_series():
    series = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 100])
    count, lower, upper = iqr_outlier_count(series)
    # Q1 = 3.25, Q3 = 7.75, IQR = 4.5 -> bounds [-3.5, 14.5]; only 100 is outside.
    assert count == 1
    assert lower == pytest.approx(-3.5)
    assert upper == pytest.approx(14.5)


def test_iqr_outlier_count_constant_series():
    # IQR = 0: no spread, so nothing is an outlier and nothing crashes.
    count, lower, upper = iqr_outlier_count(pd.Series([5, 5, 5, 5]))
    assert count == 0
    assert lower == pytest.approx(5.0)
    assert upper == pytest.approx(5.0)


def test_correlation_matrix_removes_negative_zero():
    # Two independent series whose Pearson correlation is a tiny negative
    # number (-0.000188): .round(2) turns it into -0.0, which the heatmap
    # would print as "-0.00". The helper must normalise it to +0.0.
    rng = np.random.default_rng(40)
    frame = pd.DataFrame({"a": rng.normal(size=400), "b": rng.normal(size=400)})
    corr = correlation_matrix(frame, ["a", "b"])
    value = corr.loc["a", "b"]
    assert value == 0.0
    assert not np.signbit(value)  # -0.0 would fail here
    assert corr.loc["a", "a"] == 1.0
    assert corr.loc["b", "b"] == 1.0


def test_correlation_matrix_keeps_other_values():
    frame = pd.DataFrame({
        "a": [1, 2, 3, 4, 5, 6, 7, 8],
        "b": [1, 2, 3, 4, 5, 6, 7, 8],
        "c": [8, 7, 6, 5, 4, 3, 2, 1],
    })
    corr = correlation_matrix(frame, ["a", "b", "c"])
    assert corr.loc["a", "b"] == pytest.approx(1.0)
    assert corr.loc["a", "c"] == pytest.approx(-1.0)
