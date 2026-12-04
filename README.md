# RetailPulse — Data Analysis Dashboard

**Faculty of Computers & Information, Zagazig University (FCI-ZU)**

A focused university Data Analysis project that reads the original UCI Online Retail
dataset, stores its **full 541,909 source records** in SQL Server, and provides
a small interactive dashboard with persistent data entry.

## Tech stack

Python 3.11 · Pandas · NumPy · Matplotlib · Seaborn · Streamlit ·
Microsoft SQL Server Express · pyodbc

## Application pages

1. **Dashboard:** Revenue, unique invoices, units sold, known customers,
   monthly trend, country and product breakdown, date/country filters.
2. **Data Management:** Add and edit sales records, save to SQL Server, and
   read saved transactions after restarting.
3. **Statistical Analysis:** Missing/duplicate diagnostics, mean, median,
   standard deviation, skewness, excess kurtosis, Matplotlib/Seaborn plots,
   groupby aggregations, and invoice-level empirical probabilities.

## Setup on Windows

Prerequisites: Python 3.11, Git, SQL Server Express and SSMS, and
**ODBC Driver 18 for SQL Server**.

From the project directory, run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set the real local SQL Server instance in `.env`:

```ini
SQL_SERVER=localhost\SQLEXPRESS
SQL_DATABASE=RetailPulseDB
SQL_DRIVER=ODBC Driver 18 for SQL Server
SQL_AUTH=windows
SQL_TRUST_SERVER_CERTIFICATE=yes
```

Do not commit `.env`. Use Windows Authentication for the local setup.

### 1. Create or upgrade the database schema (required before full import)

Open **SSMS**, connect to `localhost\SQLEXPRESS`, and execute the **entire**
`sql/schema.sql` file. **Run it again even if the old Sales table already
exists**: the original table rejected negative prices, while the complete
source has two such records. The updated script safely expands UnitPrice to
`DECIMAL(18,6)`, removes the old price restriction, and adds a row-source
tracking column to resume interrupted imports. It does not delete existing sales.

### 2. Import the FULL original dataset

Download the original source from
https://archive.ics.uci.edu/dataset/352/online+retail
and save it locally as `data/Online Retail.xlsx`. If this exact file is already
in that folder, do not download a second copy.

```powershell
.\.venv\Scripts\python.exe seed_data.py --file "data/Online Retail.xlsx"
```

- **No sampling**; the expected source has **541,909 data rows**.
- The script retains cancellations, negative quantities, negative prices, zero
  prices, and missing optional Description/CustomerID.
- Batches of 3,000 rows are committed separately, so a failed or interrupted
  run can resume by executing the same command.
- If all original rows have already been imported, the command safely does
  nothing. A changed/partial noncontiguous source is rejected, not combined
  silently.
- Check progress messages and the final `SUCCESS` report before proceeding.
- The database retains the raw values; valid-sales filtering is performed in
  Pandas for the KPIs rather than deleting source records.

Check the result in SSMS:

```sql
USE RetailPulseDB;
SELECT [Source], COUNT(*) AS RowsStored
FROM dbo.Sales
GROUP BY [Source];

SELECT COUNT(*) AS ImportedRows
FROM dbo.Sales
WHERE [Source] = N'dataset';
```

Expected imported count: **541909**. Manually entered transactions appear
separately as `Source='manual'`.

### 3. Run the dashboard

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Verify: Add a positive-price sale in **Data Management**, open the Dashboard
to view updated KPIs, restart the app and confirm the sale persists. You can
edit the record and confirm the change remains after restart.

## Concepts from seven lectures

| Lecture | Implemented examples |
|---|---|
| 1 — Data Analytics | Sales questions and business KPIs |
| 2 — Understanding Data | Excel load, DataFrame, basic statistics |
| 3 — Data Preprocessing | Missing values, duplicate diagnostics, type conversions, valid-sales filtering |
| 4 — Skewness & Kurtosis | Pandas `skew()` / `kurt()` |
| 5 — Visualization | Line, bar, histogram, box, scatter |
| 6 — Grouping & Aggregation | `groupby`, `agg`, `sum`, `mean`, `count` |
| 7 — Probability | Complement, addition, conditional probability and Bayes using invoice frequencies |

## Data rules and limitations

- **Source:** UCI Online Retail data, Dec 2010–Dec 2011. Source rows may
  include negative quantities/prices; do not drop or overwrite them.
- An `InvoiceNo` beginning with `C` is treated as cancellation; one
  invoice may contain multiple item rows.
- Positive sales KPIs exclude cancellation codes, nonpositive quantities,
  and nonpositive prices. This is gross sales revenue, **not profit**.
- Invoice-level probabilities treat each unique invoice once, rather than
  treating each product row as a separate order. These are descriptive
  historical rates, not predictive probabilities.
- `CustomerID` and `Description` may be NULL. `Source='manual'` marks
  demonstration transactions separate from the imported original data.
- The app is a **local classroom project**, not a cloud or production service.

## Project files

```text
app.py                 Streamlit UI
database.py            SQL Server data access
analysis.py            Pandas analytics and probability
seed_data.py           Full import, batched and resumable
sql/schema.sql         Create/upgrade SQL Server schema
data/README.md         Original dataset attribution
requirements.txt       Python packages
.env.example           Configuration example (no secrets)
.gitignore             Ignores local environment/data files
README.md              Project overview and setup
```

## Dataset attribution

Online Retail, UCI Machine Learning Repository:
https://archive.ics.uci.edu/dataset/352/online+retail

Team membership: up to four students from the same section; names to be
provided at academic submission.
