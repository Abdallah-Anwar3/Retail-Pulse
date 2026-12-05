"""Pandas transformations tied to the seven Data Analysis lectures."""
import numpy as np
import pandas as pd


def prepare(df):
    """Keep original rows; exclude cancelled/invalid sales only from revenue."""
    df = df.copy()
    if df.empty:
        return df
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
    df["Country"] = df["Country"].fillna("Unknown")
    df["Cancelled"] = df["InvoiceNo"].astype(str).str.upper().str.startswith("C")
    df["TotalSales"] = df["Quantity"] * df["UnitPrice"]
    return df


def valid_sales(df):
    if df.empty:
        return df.copy()
    return df.loc[
        (~df["Cancelled"]) & (df["Quantity"] > 0) &
        (df["UnitPrice"] > 0) & df["InvoiceDate"].notna()
    ].copy()


def kpis(df):
    sales = valid_sales(df)
    return {
        "revenue": float(sales["TotalSales"].sum()) if not sales.empty else 0.0,
        "orders": int(sales["InvoiceNo"].nunique()) if not sales.empty else 0,
        "units": int(sales["Quantity"].sum()) if not sales.empty else 0,
        "customers": int(sales["CustomerID"].nunique()) if not sales.empty else 0,
    }


def monthly_revenue(df):
    s = valid_sales(df)
    if s.empty:
        return pd.Series(dtype=float)
    return s.groupby(s["InvoiceDate"].dt.to_period("M"))["TotalSales"].sum().sort_index()


def top_products(df, n=8):
    s = valid_sales(df)
    if s.empty:
        return pd.Series(dtype=float)
    return (s.groupby("Description", dropna=False)["TotalSales"].sum()
            .sort_values(ascending=False).head(n))


def sales_by_country(df, n=8):
    s = valid_sales(df)
    if s.empty:
        return pd.Series(dtype=float)
    return s.groupby("Country")["TotalSales"].sum().sort_values(ascending=False).head(n)


def statistical_summary(df):
    s = valid_sales(df)
    if s.empty:
        return {}
    return {
        "Mean Quantity": float(s["Quantity"].mean()),
        "Median Quantity": float(s["Quantity"].median()),
        "Min Quantity": float(s["Quantity"].min()),
        "Max Quantity": float(s["Quantity"].max()),
        "Std Quantity": float(s["Quantity"].std()) if len(s) > 1 else np.nan,
        "Skewness Quantity": float(s["Quantity"].skew()) if len(s) > 2 else np.nan,
        "Excess Kurtosis Quantity": float(s["Quantity"].kurt()) if len(s) > 3 else np.nan,
    }


def probability_table(df, country="United Kingdom"):
    """Invoice-level empirical probabilities; not predictive probabilities."""
    if df.empty:
        return {}
    # One row per invoice, so multi-line orders do not skew probabilities.
    orders = (df.groupby("InvoiceNo", as_index=False)
                .agg(Country=("Country", "first"), Cancelled=("Cancelled", "max")))
    count = len(orders)
    if not count:
        return {}
    event_a = orders["Cancelled"]
    event_b = orders["Country"].eq(country)
    p_a = float(event_a.mean())
    p_b = float(event_b.mean())
    p_intersection = float((event_a & event_b).mean())
    # Addition, complement, conditional probability and Bayes (equivalent count check)
    return {
        "P(Cancelled)": p_a,
        "P(Not Cancelled)": 1 - p_a,
        f"P(Cancelled | {country})": p_intersection / p_b if p_b else np.nan,
        f"P({country} | Cancelled)": p_intersection / p_a if p_a else np.nan,
        f"P(Cancelled OR {country})": p_a + p_b - p_intersection,
    }


def correlation_matrix(df, columns):
    """Correlation matrix rounded to 2 decimals, with -0.0 shown as 0.0.

    A tiny negative correlation (e.g. -0.004) rounds to -0.0, which formats
    as "-0.00" on the heatmap. Replacing exact zeros with +0.0 keeps the
    display clean ("0.00"); every other value is unchanged.
    """
    corr = df[list(columns)].corr(numeric_only=True).round(2)
    return corr.mask(corr == 0, 0.0)


def iqr_outlier_count(series):
    """Count IQR outliers in a numeric series (lecture 3 diagnostic).

    Returns (count, lower, upper) with Q1/Q3 quartiles, IQR = Q3 - Q1,
    lower = Q1 - 1.5*IQR, upper = Q3 + 1.5*IQR. Outliers are counted
    only — the caller never removes rows. A constant series (IQR = 0)
    has no spread, so its outlier count is 0 and the bounds equal the
    constant value instead of dividing by zero.
    """
    values = pd.to_numeric(series, errors="coerce").dropna()
    if values.empty:
        return (0, float("nan"), float("nan"))
    q1 = float(values.quantile(0.25))
    q3 = float(values.quantile(0.75))
    iqr = q3 - q1
    if iqr == 0:
        return (0, q1, q3)
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    count = int(((values < lower) | (values > upper)).sum())
    return (count, lower, upper)
