"""Import the complete UCI Online Retail workbook into SQL Server.

The source file has 541,909 rows. Unlike the earlier sample importer, this
script retains ALL rows, including negative prices/quantities and missing
optional fields. It commits in batches and can resume an interrupted import.

Before running:
  1. Execute the CURRENT sql/schema.sql in SSMS (schema upgrade).
  2. Place the original workbook at data/Online Retail.xlsx.
  3. Configure SQL Server in the local .env file.

Run:
  python seed_data.py --file "data/Online Retail.xlsx"
"""
import argparse
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
from database import db

REQUIRED = [
    "InvoiceNo", "StockCode", "Description", "Quantity",
    "InvoiceDate", "UnitPrice", "CustomerID", "Country",
]
MANDATORY = ["InvoiceNo", "StockCode", "Quantity", "InvoiceDate", "UnitPrice", "Country"]
PRICE_PRECISION = Decimal("0.000001")
INSERT_SQL = """
INSERT INTO dbo.Sales (
    InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice,
    CustomerID, Country, [Source], SourceRowIndex
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, N'dataset', ?)
"""


def text_value(value):
    """Convert Excel text or numeric IDs to text; preserve missing as NULL."""
    if pd.isna(value):
        return None
    if isinstance(value, (float, int)) and float(value).is_integer():
        return str(int(value))
    return str(value)


def load_full_dataset(file_path):
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Excel/CSV file not found: {path}")
    if path.suffix.lower() in (".xlsx", ".xls"):
        frame = pd.read_excel(path)
    elif path.suffix.lower() == ".csv":
        frame = pd.read_csv(path)
    else:
        raise ValueError("Supported dataset files: .xlsx, .xls, .csv")

    missing_columns = sorted(set(REQUIRED) - set(frame.columns))
    if missing_columns:
        raise ValueError(f"Missing dataset columns: {missing_columns}")
    frame = frame.loc[:, REQUIRED].copy()
    if frame.empty:
        raise ValueError("The supplied dataset is empty.")

    # Check instead of deleting source rows, preserving the full dataset.
    for field in MANDATORY:
        if frame[field].isna().any():
            raise ValueError(f"Source has missing required data in {field}; import stopped.")
    for field, max_length in (
        ("InvoiceNo", 30), ("StockCode", 30), ("Description", 255),
        ("CustomerID", 30), ("Country", 80),
    ):
        lengths = frame[field].dropna().map(lambda v: len(text_value(v)))
        if not lengths.empty and lengths.max() > max_length:
            raise ValueError(f"{field} has a value longer than SQL column limit {max_length}.")

    frame["Quantity"] = pd.to_numeric(frame["Quantity"], errors="raise")
    frame["UnitPrice"] = pd.to_numeric(frame["UnitPrice"], errors="raise")
    frame["InvoiceDate"] = pd.to_datetime(frame["InvoiceDate"], errors="coerce")
    if frame["InvoiceDate"].isna().any():
        raise ValueError("Unparseable InvoiceDate; import stopped without discarding records.")
    if frame["Quantity"].isna().any() or (frame["Quantity"] == 0).any():
        raise ValueError("Quantity has NULL or zero, incompatible with table CHECK constraint.")
    if (frame["Quantity"] != frame["Quantity"].astype("int64")).any():
        raise ValueError("Non-integer quantities found, refusing silent rounding.")
    if frame["UnitPrice"].isna().any():
        raise ValueError("UnitPrice contains missing or invalid numbers.")
    return frame


def make_parameters(row_number, row):
    invoice, stock, desc, quantity, when, price, customer, country = row
    return (
        text_value(invoice),
        text_value(stock),
        text_value(desc),
        int(quantity),
        when.to_pydatetime() if hasattr(when, "to_pydatetime") else when,
        Decimal(str(price)).quantize(PRICE_PRECISION),
        text_value(customer),
        text_value(country),
        int(row_number),  # Excel row 2 is first data record (row 1 = headers).
    )


def import_full_dataset(frame, batch_size=3000):
    total = len(frame)
    # The import sequence consists of contiguous Excel rows numbered 2..N+1.
    # This allows a rerun after a failure to resume safely.
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*), MIN(SourceRowIndex), MAX(SourceRowIndex)
            FROM dbo.Sales WHERE [Source] = N'dataset'
        """)
        existing, first_row, last_row = cursor.fetchone()

    if existing:
        if first_row != 2 or last_row != existing + 1 or existing > total:
            raise RuntimeError(
                "Existing dataset rows are not a contiguous import of this file. "
                "Do not import again before checking dbo.Sales in SSMS."
            )
        print(f"Found {existing:,} imported rows; continuing from Excel row {existing + 2}.")
    if existing == total:
        print(f"Already imported: {total:,} rows. Nothing to do.")
        return

    for start in range(existing, total, batch_size):
        stop = min(start + batch_size, total)
        subset = frame.iloc[start:stop]
        params = [
            make_parameters(pos + 2, row)
            for pos, row in enumerate(subset.itertuples(index=False, name=None), start=start)
        ]
        with db() as conn:
            cursor = conn.cursor()
            cursor.fast_executemany = True
            cursor.executemany(INSERT_SQL, params)
        print(f"Committed {stop:,} / {total:,} rows", flush=True)

    with db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM dbo.Sales WHERE [Source] = N'dataset'
        """)
        final_count = cursor.fetchone()[0]
    if final_count != total:
        raise RuntimeError(f"Import count mismatch: expected {total}, got {final_count}.")
    print(f"SUCCESS: Imported all {final_count:,} rows into RetailPulseDB.dbo.Sales.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import every row of the Online Retail workbook.")
    parser.add_argument("--file", required=True, help="Path to original Online Retail.xlsx")
    parser.add_argument("--batch-size", type=int, default=3000)
    args = parser.parse_args()
    if args.batch_size < 1 or args.batch_size > 10000:
        parser.error("--batch-size must be between 1 and 10000")
    import_full_dataset(load_full_dataset(args.file), batch_size=args.batch_size)
