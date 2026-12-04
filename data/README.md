# Original source dataset

UCI Machine Learning Repository — **Online Retail** (2010–2011):
https://archive.ics.uci.edu/dataset/352/online+retail

Place the original `Online Retail.xlsx` in this `data/` directory on your
local machine. It contains **541,909 rows** with these eight columns:

`InvoiceNo`, `StockCode`, `Description`, `Quantity`,
`InvoiceDate`, `UnitPrice`, `CustomerID`, `Country`.

The SQL Server import includes every original record, **not a random sample**.
Missing CustomerID and Description are retained as SQL NULL values; returns and
negative amounts are retained too. The app uses a separate filtered view to
calculate sales KPIs.

To import: run the latest `sql/schema.sql` in SSMS first, then from the project
root run `python seed_data.py --file "data/Online Retail.xlsx"` using your
project's Python virtual environment.

Do not publicly publish customer-level raw data without checking license and
privacy obligations. Dataset source and attribution are linked above.
