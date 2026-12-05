# RetailPulse — Data Analysis Dashboard

**Faculty of Computers & Information, Zagazig University (FCI-ZU)**

A focused university Data Analysis project that reads the original UCI Online Retail
dataset, stores its **full 541,909 source records** in SQL Server, and provides
a small interactive dashboard with persistent data entry.

## Tech stack

Python 3.11 · Pandas · NumPy · Matplotlib · Seaborn · Streamlit ·
Microsoft SQL Server Express · pyodbc

## Application pages

1. **Login / Register:** every user has their own account. The course dataset
   is shared course data every logged-in user analyses; the sales records a
   user adds are private to that user only (see "Accounts and private data").
2. **Dashboard:** Revenue, unique invoices, units sold, known customers,
   monthly trend, country and product breakdown, date/country filters.
3. **Data Management:** Add, edit and delete your own sales records, save to
   SQL Server, and read your saved transactions after restarting.
4. **Statistical Analysis:** Missing/duplicate diagnostics, mean, median,
   standard deviation, skewness, excess kurtosis, Matplotlib/Seaborn plots,
   groupby aggregations, and invoice-level empirical probabilities.

## Accounts and private data

- Register from the login page (username: 3–50 characters, letters, digits,
  dot, underscore or hyphen; password: at least 6 characters). Passwords are
  stored only as salted SHA-256 hashes in `dbo.Users` — never in plain text
  (see `auth.py`).
- **Shared:** the imported UCI dataset rows (`Source='dataset'`) are the same
  course data for every user, and the Dashboard and Statistical Analysis pages
  analyse them for everyone.
- **Private:** every record you add through Data Management is saved with your
  username (`OwnerUsername`). You only ever see, edit or delete your own
  manual records; other users' records are never shown to you. Dataset rows
  cannot be edited or deleted from the app.
- Log out from the sidebar. Manual rows added before the `OwnerUsername`
  upgrade keep a NULL owner and are not shown under any user.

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
It also creates the `dbo.Users` table and the `OwnerUsername` column used by
the login page; run it again after upgrading from a version without them.

Without SSMS, the same file can be run from the project root instead:
`.\.venv\Scripts\python.exe run_schema.py`.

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

Verify: Register a user, add a positive-price sale in **Data Management**,
open the Dashboard to view updated KPIs, restart the app and confirm the sale
persists. You can edit the record and confirm the change remains after restart.
Register a second user and confirm the first user's records are not visible.

## Concepts from seven lectures

| Lecture                    | Implemented examples                                                                                                           |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| 1 — Data Analytics         | Sales questions and business KPIs                                                                                              |
| 2 — Understanding Data     | Excel load, DataFrame, basic statistics                                                                                        |
| 3 — Data Preprocessing     | Missing values, duplicate diagnostics, type conversions, valid-sales filtering, IQR outlier diagnostics (counted, not removed) |
| 4 — Skewness & Kurtosis    | Pandas `skew()` / `kurt()`                                                                                                     |
| 5 — Visualization          | Line, bar, histogram, box, scatter, correlation heatmap, pie chart, area chart                                                 |
| 6 — Grouping & Aggregation | `groupby`, `agg`, `sum`, `mean`, `count`                                                                                       |
| 7 — Probability            | Complement, addition, conditional probability and Bayes using invoice frequencies                                              |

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
app.py                 Streamlit UI, login gate, per-user pages
auth.py                Salted password hashing and account rules
database.py            SQL Server data access, users, per-user sales
analysis.py            Pandas analytics and probability (modified in this pack: IQR outlier diagnostics, correlation_matrix (v2.1))
seed_data.py           Full import, batched and resumable
run_schema.py          Run sql/schema.sql from the terminal (no SSMS needed)
sql/schema.sql         Create/upgrade SQL Server schema (incl. Users)
data/README.md         Original dataset attribution
requirements.txt       Python packages
.env.example           Configuration example (no secrets)
.gitignore             Ignores local environment/data files
README.md              Project overview and setup
tests/                 pytest checks for analysis.py and auth.py
.github/workflows/ci.yml   Runs the tests on every push
```

## Dataset attribution

Online Retail, UCI Machine Learning Repository:
https://archive.ics.uci.edu/dataset/352/online+retail

Team membership: up to four students from the same section; names to be
provided at academic submission.
