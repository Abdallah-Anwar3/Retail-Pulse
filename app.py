"""RetailPulse: three-page university Data Analysis dashboard."""

from datetime import datetime

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st

from database import (
    delete_sale,
    load_my_manual_sales,
    load_sales,
    add_sale,
    register_user,
    update_sale,
    verify_user,
)
from analysis import (
    prepare, valid_sales, kpis, monthly_revenue, top_products,
    sales_by_country, statistical_summary, probability_table,
    iqr_outlier_count, correlation_matrix
)

st.set_page_config(page_title="RetailPulse", page_icon="📊", layout="wide")
st.title("RetailPulse | Sales Data Analysis")
st.caption("FCI-ZU Data Analysis project • Seven-lecture practical demonstration")


def show_auth_page():
    """Login / register gate. Nothing else in the app runs before login."""
    if "auth_mode" not in st.session_state:
        st.session_state.auth_mode = "login"
    mode = st.radio("Account", ["login", "register"], index=0 if st.session_state.auth_mode == "login" else 1,
                    format_func=lambda x: "Login" if x == "login" else "Register a new account",
                    horizontal=True)
    st.session_state.auth_mode = mode
    username = st.text_input("Username", key="auth_username")
    password = st.text_input("Password", type="password", key="auth_password")
    if mode == "register":
        confirm = st.text_input("Confirm password", type="password", key="auth_confirm")
        st.caption("Username: 3-50 characters (letters, digits, dot, underscore, hyphen). "
                   "Password: at least 6 characters.")
        if st.button("Create account", type="primary"):
            if password != confirm:
                st.error("The two passwords do not match.")
            else:
                try:
                    register_user(username, password)
                except Exception as error:
                    st.error(str(error))
                    st.caption("If the error mentions dbo.Users, run the updated "
                               "sql/schema.sql in SSMS first.")
                else:
                    st.session_state.username = username.strip()
                    st.session_state.flash = f"Account created. Welcome, {username.strip()}!"
                    st.rerun()
    else:
        if st.button("Login", type="primary"):
            try:
                ok = verify_user(username, password)
            except Exception as error:
                st.error(f"Could not check the login: {error}")
                st.caption("If the error mentions dbo.Users, run the updated "
                           "sql/schema.sql in SSMS first.")
            else:
                if ok:
                    st.session_state.username = username.strip()
                    st.rerun()
                else:
                    st.error("Invalid username or password.")


if "username" not in st.session_state:
    st.session_state.username = None

if not st.session_state.username:
    show_auth_page()
    st.stop()

username = st.session_state.username
st.sidebar.success(f"Signed in as: {username}")
if st.sidebar.button("Logout"):
    st.session_state.username = None
    st.session_state.auth_mode = "login"  # back to the login form, not register
    st.cache_data.clear()
    st.rerun()


@st.cache_data(ttl=600)
def load_data_cached(user):
    """Shared dataset rows plus this user's manual rows (cached 10 minutes)."""
    return prepare(load_sales(user))


def get_data():
    try:
        return load_data_cached(username)
    except Exception as error:
        st.error("SQL Server connection failed. Check .env and run sql/schema.sql in SSMS.")
        st.code(str(error))
        st.stop()


def refresh_data():
    """Drop the cache so the next load re-reads the database, then reload."""
    st.cache_data.clear()
    st.rerun()


raw = get_data()
# One-time message (e.g. "Account created", add/edit/delete confirmations)
# shown after an action that reruns the page — a plain st.success here would
# vanish on the immediate rerun. Rendered once, on whichever page lands.
if st.session_state.get("flash"):
    st.success(st.session_state.flash)
    del st.session_state.flash
view = st.sidebar.radio("Pages", ["Dashboard", "Data Management", "Statistical Analysis"])
st.sidebar.caption(f"Rows stored: {len(raw):,} | SQL Server")
st.sidebar.info("Sales KPIs exclude cancelled invoices, negative quantities and zero-price items.")
st.sidebar.caption("Course dataset rows are shared. Manual records are private: "
                   "each user only sees the records they added themselves.")

if view == "Dashboard":
    if raw.empty:
        st.warning("No records yet. Import the full dataset using seed_data.py or add a sale.")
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
            x = range(len(series))
            ax.plot(x, series.values, marker="o")
            ax.fill_between(x, series.values, alpha=0.3)
            ax.set_xticks(list(x))
            ax.set_xticklabels(series.index.astype(str))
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
    st.subheader("Revenue Share by Country")
    top_countries = sales_by_country(filtered, n=8)
    if not top_countries.empty:
        total_revenue = float(valid_sales(filtered)["TotalSales"].sum())
        other_revenue = total_revenue - float(top_countries.sum())
        labels = list(top_countries.index)
        values = [float(v) for v in top_countries.values]
        if other_revenue > 0:
            labels.append("Other")
            values.append(other_revenue)
        fig, ax = plt.subplots(figsize=(8, 4))
        # No text on the pie itself: with the UK at ~85% the other slices are
        # slivers, so any in-pie labels pile up on each other. Every share is
        # shown in the legend on the right instead ("Country — XX.X%").
        legend_labels = [f"{label} — {value / total_revenue * 100:.1f}%"
                         for label, value in zip(labels, values)]
        wedges, _ = ax.pie(values, startangle=90)
        ax.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(1, 0.5))
        ax.axis("equal")
        fig.tight_layout()
        st.pyplot(fig)
        plt.close(fig)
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
                         price, customer, country, username)
                st.session_state.flash = "Saved to SQL Server. Reopen Dashboard to see updated KPIs."
                refresh_data()
            except Exception as error:
                st.error(f"Could not save sale: {error}")

    my_records = load_my_manual_sales(username)
    st.subheader("My Stored Records")
    st.caption("Only the records you added yourself. Other users' records are never shown here.")
    st.dataframe(my_records.sort_values("SaleID", ascending=False).head(200)
                 if not my_records.empty else my_records,
                 hide_index=True, use_container_width=True)
    st.caption("Showing your 200 most recently added rows. No records are deleted automatically.")

    if not my_records.empty:
        st.subheader("Edit One of My Records")
        sale_ids = my_records["SaleID"].astype(int).tolist()
        selected_id = st.selectbox("Select SaleID", sale_ids,
                                  format_func=lambda x: f"SaleID {x}")
        item = my_records.loc[my_records["SaleID"] == selected_id].iloc[0]
        with st.form("edit_sale"):
            new_description = st.text_input("Description", value=str(item["Description"]) if pd.notna(item["Description"]) else "")
            new_quantity = st.number_input("Quantity (negative for imported cancellation/return)",
                                           value=int(item["Quantity"]), step=1)
            new_price = st.number_input("Unit Price (GBP)", min_value=0.0,
                                        value=float(item["UnitPrice"]), step=1.0)
            new_country = st.text_input("Country", value=str(item["Country"]))
            if st.form_submit_button("Update Selected Record"):
                try:
                    update_sale(selected_id, new_description, new_quantity, new_price, new_country, username)
                    st.session_state.flash = "Saved changes to SQL Server."
                    refresh_data()
                except Exception as error:
                    st.error(f"Update failed: {error}")

        st.subheader("Delete One of My Records")
        delete_id = st.selectbox("Select SaleID to delete", sale_ids,
                                 format_func=lambda x: f"SaleID {x}", key="delete_sale_id")
        confirm_delete = st.checkbox("I understand this record will be permanently deleted.",
                                     key="confirm_delete")
        if st.button("Delete Selected Record", disabled=not confirm_delete):
            try:
                delete_sale(delete_id, username)
                st.session_state.flash = f"SaleID {delete_id} deleted."
                refresh_data()
            except Exception as error:
                st.error(f"Delete failed: {error}")

else:
    st.subheader("Exploratory Data Analysis")
    if raw.empty:
        st.warning("Import the full dataset or add a sale first.")
        st.stop()
    st.write("**Data quality:** pandas `isnull()`, `duplicated()`, `describe()`.")
    q1, q2, q3 = st.columns(3)
    q1.metric("Missing Customer IDs", int(raw["CustomerID"].isna().sum()))
    q2.metric("Potential duplicate content rows", int(raw.drop(columns=["SaleID", "Source", "TotalSales", "Cancelled"], errors="ignore").duplicated().sum()))
    q3.metric("Cancellation records", int(raw["Cancelled"].sum()))
    st.caption("Repeated item rows may be legitimate. These counts are diagnostics; rows are not silently removed.")
    s = valid_sales(raw)
    if not s.empty:
        out_count, out_lower, out_upper = iqr_outlier_count(s["Quantity"])
        st.write("**Outlier diagnostics (IQR rule): Quantity**")
        st.metric("IQR outliers (Quantity)", f"{out_count:,}")
        st.caption(f"Bounds: Q1 − 1.5×IQR = {out_lower:,.2f}, Q3 + 1.5×IQR = {out_upper:,.2f}. "
                   f"In practice, outliers here are Quantity > {out_upper:,.2f}. "
                   "Outliers are counted only — no rows are removed.")
        st.write("**Pandas statistical summary**")
        stats = statistical_summary(raw)
        st.dataframe(pd.DataFrame({"Statistic": list(stats), "Value": list(stats.values())}),
                     hide_index=True, use_container_width=True)
        # Display cap at the 99th percentile: nearly all the mass is near 0
        # while the max is ~81k, so the full-range axis squashes the
        # distribution into one thin sliver. Display limit only — the data,
        # the stats table and the full-range numbers are unchanged.
        q_cap = float(s["Quantity"].quantile(0.99))
        q_share = float((s["Quantity"] <= q_cap).mean() * 100)
        q_min, q_max = float(s["Quantity"].min()), float(s["Quantity"].max())
        st.write("**Histogram and Box Plot: Quantity**")
        fig, ax = plt.subplots(figsize=(9, 3))
        # binrange must match the display cap: without it the 30 bins are
        # computed over the full 1–80,995 range and the 0–100 view shows a
        # single giant bar (the first bin). Binning is display-only here.
        sns.histplot(s["Quantity"], bins=30, binrange=(0, q_cap), ax=ax)
        ax.set_xlim(0, q_cap)
        # Log count axis: the first bin holds ~99% of rows, so a linear axis
        # draws one giant bar and hides the decay of the tail entirely.
        ax.set_yscale("log")
        ax.set_xlabel("Quantity")
        ax.set_ylabel("Count (log scale)")
        st.pyplot(fig)
        plt.close(fig)
        fig, ax = plt.subplots(figsize=(9, 3))
        sns.boxplot(x=s["Quantity"], ax=ax)
        ax.set_xlim(0, q_cap)
        ax.set_xlabel("Quantity")
        st.pyplot(fig)
        plt.close(fig)
        st.caption(f"Quantity ≤ {q_cap:,.0f} shown — {q_share:.1f}% of valid rows; "
                   f"full range {q_min:,.0f}–{q_max:,.0f}. Count axis is log scale. "
                   "Display limit only; no data changed.")
        st.write("**Scatter Plot: Unit Price vs. Quantity (sample)**")
        sample = s.sample(n=min(1000, len(s)), random_state=42)
        px_cap = float(sample["UnitPrice"].quantile(0.99))
        py_cap = float(sample["Quantity"].quantile(0.99))
        px_share = float(((sample["UnitPrice"] <= px_cap)
                          & (sample["Quantity"] <= py_cap)).mean() * 100)
        fig, ax = plt.subplots(figsize=(9, 3))
        sns.scatterplot(data=sample, x="UnitPrice", y="Quantity", alpha=.5, ax=ax)
        ax.set_xlim(0, px_cap)
        ax.set_ylim(0, py_cap)
        st.pyplot(fig)
        plt.close(fig)
        st.caption(f"Unit Price ≤ £{px_cap:,.2f} and Quantity ≤ {py_cap:,.0f} shown — "
                   f"{px_share:.1f}% of sampled rows. Display limit only; no data changed.")
        st.write("**Correlation Heatmap: Quantity, Unit Price, Total Sales**")
        fig, ax = plt.subplots(figsize=(6, 4))
        sns.heatmap(correlation_matrix(s, ["Quantity", "UnitPrice", "TotalSales"]),
                    annot=True, fmt=".2f", cmap="Blues", ax=ax)
        st.pyplot(fig)
        plt.close(fig)
        st.caption("Correlation between the three numeric columns (1.00 = perfect positive correlation).")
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
