"""Minimal SQL Server data access using parameterized queries."""
import os
from contextlib import contextmanager

import pandas as pd
import pyodbc
from dotenv import load_dotenv

load_dotenv()

TABLE = "dbo.Sales"


def get_connection():
    server = os.getenv("SQL_SERVER", "").strip()
    database = os.getenv("SQL_DATABASE", "RetailPulseDB").strip()
    driver = os.getenv("SQL_DRIVER", "ODBC Driver 18 for SQL Server").strip()
    if not server:
        raise ValueError("Set SQL_SERVER in .env using your SSMS server name.")

    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        "Encrypt=yes",
        "TrustServerCertificate=" + os.getenv("SQL_TRUST_SERVER_CERTIFICATE", "yes"),
    ]
    if os.getenv("SQL_AUTH", "windows").lower() == "windows":
        parts.append("Trusted_Connection=yes")
    else:
        username = os.getenv("SQL_USERNAME", "")
        password = os.getenv("SQL_PASSWORD", "")
        if not username or not password:
            raise ValueError("SQL_AUTH=sql requires SQL_USERNAME and SQL_PASSWORD in .env.")
        parts += [f"UID={username}", f"PWD={password}"]
    return pyodbc.connect(";".join(parts), timeout=10)


@contextmanager
def db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def load_sales():
    with db() as conn:
        rows = pd.read_sql_query(
            """SELECT SaleID, InvoiceNo, StockCode, Description, Quantity,
                      InvoiceDate, UnitPrice, CustomerID, Country, [Source]
               FROM dbo.Sales ORDER BY SaleID""",
            conn,
        )
    return rows


def add_sale(invoice, stock, description, quantity, when, price, customer, country):
    if not invoice.strip() or not stock.strip() or not country.strip():
        raise ValueError("Invoice, stock code, and country are required.")
    if int(quantity) <= 0 or float(price) < 0:
        raise ValueError("Quantity must be positive and price cannot be negative.")
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO dbo.Sales
               (InvoiceNo, StockCode, Description, Quantity, InvoiceDate,
                UnitPrice, CustomerID, Country, [Source])
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, N'manual')""",
            invoice.strip(), stock.strip(), description.strip() or None,
            int(quantity), when, round(float(price), 2),
            customer.strip() or None, country.strip(),
        )


def update_sale(sale_id, description, quantity, price, country):
    if int(quantity) == 0 or float(price) < 0 or not country.strip():
        raise ValueError("Quantity cannot be 0, price must be nonnegative, and country is required.")
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE dbo.Sales
               SET Description=?, Quantity=?, UnitPrice=?, Country=?
               WHERE SaleID=?""",
            description.strip() or None, int(quantity),
            round(float(price), 2), country.strip(), int(sale_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("SaleID not found; no record updated.")
