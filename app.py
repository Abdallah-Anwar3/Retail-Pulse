"""RetailPulse: three-page university Data Analysis dashboard."""
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st

from database import load_sales, add_sale, update_sale
from analysis import (
    prepare, valid_sales, kpis, monthly_revenue, top_products,
    sales_by_country, statistical_summary, probability_table
)

st.set_page_config(page_title="RetailPulse", page_icon="📊", layout="wide")
st.title("RetailPulse | Sales Data Analysis")
st.caption("FCI-ZU Data Analysis project • Seven-lecture practical demonstration")


def get_data():
    try:
        return prepare(load_sales())
    except Exception as error:
        st.error("SQL Server connection failed. Check .env and run sql/schema.sql in SSMS.")
        st.code(str(error))
        st.stop()


raw = get_data()
view = st.sidebar.radio("Pages", ["Dashboard", "Data Management", "Statistical Analysis"])
st.sidebar.caption(f"Rows stored: {len(raw):,} | SQL Server")
st.sidebar.info("Sales KPIs exclude cancelled invoices, negative quantities and zero-price items.")

if view == "Dashboard":
    if raw.empty:
        st.warning("No records yet. Import the sample using seed_data.py or add a sale.")
        st.stop()
    st.subheader("Filters")
    countries = sorted(raw["Country"].dropna().astype(str).unique())
    selected_countries = st.multiselect("Country", countries, default=countries)
    filtered = raw[raw["Country"].isin(selected_countries)].copy()
    date_values = raw["InvoiceDate"].dropna()
    if not date_values.empty:
        first, last = date_values.min().date(), date_values.max().date()
        period = st.date_input("Invoice date range", value=(first, last),
                               min_value=first, max_value=last)
        if isinstance(period, tuple) and len(period) == 2:
            start, end = period
            filtered = filtered[
                filtered["InvoiceDate"].dt.date.between(start, end)
            ]
    metrics = kpis(filtered)
    cols = st.columns(4)
    cols[0].metric("Total Revenue (GBP)", f"£{metrics['revenue']:,.2f}")
    cols[1].metric("Orders", f"{metrics['orders']:,}")
    cols[2].metric("Units Sold", f"{metrics['units']:,}")
    cols[3].metric("Customers (known IDs)", f"{metrics['customers']:,}")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Monthly Sales")
        series = monthly_revenue(filtered)
        if not series.empty:
            fig, ax = plt.subplots(figsize=(7, 3.5))
            ax.plot(series.index.astype(str), series.values, marker="o")
            ax.set_ylabel("Revenue (GBP)")
            ax.tick_params(axis="x", labelrotation=45)
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
        else:
            st.info("No valid sales in this period.")
    with col2:
        st.subheader("Top Countries by Revenue")
        series = sales_by_country(filtered)
        if not series.empty:
            fig, ax = plt.subplots(figsize=(7, 3.5))
            series.sort_values().plot.barh(ax=ax)
            ax.set_xlabel("Revenue (GBP)")
            fig.tight_layout()
            st.pyplot(fig)
            plt.close(fig)
    st.subheader("Top Products by Revenue")
    products = top_products(filtered)
    if not products.empty:
        st.dataframe(products.rename("Revenue (GBP)").reset_index(),
                     hide_index=True, use_container_width=True)
    st.caption("Historical data is from 2010–2011; manual demonstration entries are tagged separately.")

elif view == "Data Management":
    st.subheader("Add a Sales Record")
    with st.form("new_sale", clear_on_submit=True):
        c1, c2 = st.columns(2)
        stock = c1.text_input("Stock Code *", "DEMO-001")
        description = c2.text_input("Product Description", "Sample Product")
        quantity = c1.number_input("Quantity *", min_value=1, value=1, step=1)
        price = c2.number_input("Unit Price (GBP) *", min_value=0.01, value=10.0, step=1.0)
        country = c1.text_input("Country *", "United Kingdom")
        customer = c2.text_input("Customer ID (optional)")
        sale_date = c1.date_input("Invoice Date", datetime.today().date())
        sale_time = c2.time_input("Invoice Time", datetime.now().time().replace(microsecond=0))
        submitted = st.form_submit_button("Save New Sale", type="primary")
        if submitted:
            try:
                invoice = "MAN-" + datetime.now().strftime("%Y%m%d%H%M%S%f")
                add_sale(invoice, stock, description, quantity,
                         datetime.combine(sale_date, sale_time),
                         price, customer, country)
                st.success("Saved to SQL Server. Reopen Dashboard to see updated KPIs.")
                st.rerun()
            except Exception as error:
                st.error(f"Could not save sale: {error}")

    st.subheader("Stored Records")
    st.dataframe(raw.sort_values("SaleID", ascending=False).head(200),
                 hide_index=True, use_container_width=True)
    st.caption("Showing the 200 most recently added rows. No records are deleted automatically.")

    if not raw.empty:
        st.subheader("Edit an Existing Record")
        sale_ids = raw["SaleID"].astype(int).tolist()
        selected_id = st.selectbox("Select SaleID", sale_ids,
                                  format_func=lambda x: f"SaleID {x}")
        item = raw.loc[raw["SaleID"] == selected_id].iloc[0]
        with st.form("edit_sale"):
            new_description = st.text_input("Description", value=str(item["Description"]) if pd.notna(item["Description"]) else "")
            new_quantity = st.number_input("Quantity (negative for imported cancellation/return)",
                                           value=int(item["Quantity"]), step=1)
            new_price = st.number_input("Unit Price (GBP)", min_value=0.0,
                                        value=float(item["UnitPrice"]), step=1.0)
            new_country = st.text_input("Country", value=str(item["Country"]))
            if st.form_submit_button("Update Selected Record"):
                try:
                    update_sale(selected_id, new_description, new_quantity, new_price, new_country)
                    st.success("Saved changes to SQL Server.")
                    st.rerun()
                except Exception as error:
                    st.error(f"Update failed: {error}")

else:
    st.subheader("Exploratory Data Analysis")
    if raw.empty:
        st.warning("Import sample data or add a sale first.")
        st.stop()
    st.write("**Data quality:** pandas `isnull()`, `duplicated()`, `describe()`.")
    q1, q2, q3 = st.columns(3)
    q1.metric("Missing Customer IDs", int(raw["CustomerID"].isna().sum()))
    q2.metric("Potential duplicate content rows", int(raw.drop(columns=["SaleID", "Source", "TotalSales", "Cancelled"], errors="ignore").duplicated().sum()))
    q3.metric("Cancellation records", int(raw["Cancelled"].sum()))
    st.caption("Repeated item rows may be legitimate. These counts are diagnostics; rows are not silently removed.")
    s = valid_sales(raw)
    if not s.empty:
        st.write("**Pandas statistical summary**")
        stats = statistical_summary(raw)
        st.dataframe(pd.DataFrame({"Statistic": list(stats), "Value": list(stats.values())}),
                     hide_index=True, use_container_width=True)
        st.write("**Histogram and Box Plot: Quantity**")
        a, b = st.columns(2)
        with a:
            fig, ax = plt.subplots(figsize=(6, 3))
            sns.histplot(s["Quantity"], bins=30, ax=ax)
            ax.set_xlabel("Quantity")
            st.pyplot(fig)
            plt.close(fig)
        with b:
            fig, ax = plt.subplots(figsize=(6, 3))
            sns.boxplot(x=s["Quantity"], ax=ax)
            ax.set_xlabel("Quantity")
            st.pyplot(fig)
            plt.close(fig)
        st.write("**Scatter Plot: Unit Price vs. Quantity (sample)**")
        fig, ax = plt.subplots(figsize=(9, 3))
        sns.scatterplot(data=s.sample(n=min(1000, len(s)), random_state=42),
                        x="UnitPrice", y="Quantity", alpha=.5, ax=ax)
        st.pyplot(fig)
        plt.close(fig)
        st.write("**Grouping and aggregation: Sales by Country**")
        by_country = (s.groupby("Country").agg(
            Sales=("TotalSales", "sum"), Average_Quantity=("Quantity", "mean"),
            Line_Count=("Quantity", "count")
        ).sort_values("Sales", ascending=False))
        st.dataframe(by_country.head(15), use_container_width=True)

    st.write("**Probability (invoice-level, empirical)**")
    chosen_country = st.selectbox("Country for conditional probability",
                                  sorted(raw["Country"].unique()))
    probabilities = probability_table(raw, chosen_country)
    st.dataframe(pd.DataFrame({"Event": list(probabilities), "Probability": list(probabilities.values())}),
                 hide_index=True, use_container_width=True)
    st.caption("Complement, addition, conditional and Bayes probabilities use unique invoices, not product lines. These are descriptive estimates, not future predictions.")
