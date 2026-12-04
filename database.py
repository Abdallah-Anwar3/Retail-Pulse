"""Minimal SQL Server data access using parameterized queries.

Per-user rule: the UCI dataset rows (Source='dataset') are the shared course
data every logged-in user analyses. Manual rows (Source='manual') belong to
exactly one user through OwnerUsername: a user only ever sees, edits or
deletes their own manual rows, never another user's.
"""

import os
from contextlib import contextmanager

import pandas as pd
import pyodbc
from dotenv import load_dotenv

from auth import hash_password, validate_password, validate_username, verify_password

load_dotenv()

TABLE = "dbo.Sales"
USERS_TABLE = "dbo.Users"

_SALES_COLUMNS = (
    "SaleID, InvoiceNo, StockCode, Description, Quantity,"
    " InvoiceDate, UnitPrice, CustomerID, Country, [Source], OwnerUsername"
)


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


# ---------------------------------------------------------------- users ---

def user_exists(username):
    """True when a user with this username already exists."""
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"SELECT 1 FROM {USERS_TABLE} WHERE Username = ?", username.strip()
        )
        return cursor.fetchone() is not None


def register_user(username, password):
    """Create a user. Raises ValueError on invalid input or a taken name."""
    username = (username or "").strip()
    error = validate_username(username) or validate_password(password)
    if error:
        raise ValueError(error)
    if user_exists(username):
        raise ValueError("This username is already taken.")
    try:
        with db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"INSERT INTO {USERS_TABLE} (Username, PasswordHash) VALUES (?, ?)",
                username,
                hash_password(password),
            )
    except pyodbc.IntegrityError:
        raise ValueError("This username is already taken.")


def verify_user(username, password):
    """True only when the username exists and the password matches."""
    username = (username or "").strip()
    if not username or not password:
        return False
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"SELECT PasswordHash FROM {USERS_TABLE} WHERE Username = ?", username
        )
        row = cursor.fetchone()
    if row is None:
        return False
    return verify_password(password, row[0])


# ---------------------------------------------------------------- sales ---

def load_sales(username):
    """Shared dataset rows plus the manual rows of this user only.

    Other users' manual rows are never returned.
    """
    with db() as conn:
        rows = pd.read_sql_query(
            f"""SELECT {_SALES_COLUMNS}
               FROM {TABLE}
               WHERE [Source] = N'dataset' OR OwnerUsername = ?
               ORDER BY SaleID""",
            conn,
            params=(username,),
        )
    return rows


def load_my_manual_sales(username):
    """Only the manual rows this user added, newest first."""
    with db() as conn:
        rows = pd.read_sql_query(
            f"""SELECT {_SALES_COLUMNS}
               FROM {TABLE}
               WHERE [Source] = N'manual' AND OwnerUsername = ?
               ORDER BY SaleID DESC""",
            conn,
            params=(username,),
        )
    return rows


def add_sale(invoice, stock, description, quantity, when, price, customer,
             country, username):
    if not invoice.strip() or not stock.strip() or not country.strip():
        raise ValueError("Invoice, stock code, and country are required.")
    if int(quantity) <= 0 or float(price) < 0:
        raise ValueError("Quantity must be positive and price cannot be negative.")
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"""INSERT INTO {TABLE}
               (InvoiceNo, StockCode, Description, Quantity, InvoiceDate,
                UnitPrice, CustomerID, Country, [Source], OwnerUsername)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, N'manual', ?)""",
            invoice.strip(), stock.strip(), description.strip() or None,
            int(quantity), when, round(float(price), 2),
            customer.strip() or None, country.strip(), username,
        )


def update_sale(sale_id, description, quantity, price, country, username):
    """Update one of the user's own manual rows; dataset rows are read-only."""
    if int(quantity) == 0 or float(price) < 0 or not country.strip():
        raise ValueError("Quantity cannot be 0, price must be nonnegative, and country is required.")
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"""UPDATE {TABLE}
               SET Description=?, Quantity=?, UnitPrice=?, Country=?
               WHERE SaleID=? AND [Source]=N'manual' AND OwnerUsername=?""",
            description.strip() or None, int(quantity),
            round(float(price), 2), country.strip(), int(sale_id), username,
        )
        if cursor.rowcount != 1:
            raise ValueError("SaleID not found, or it is not one of your records.")


def delete_sale(sale_id, username):
    """Delete one of the user's own manual rows; dataset rows are read-only."""
    with db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"""DELETE FROM {TABLE}
               WHERE SaleID=? AND [Source]=N'manual' AND OwnerUsername=?""",
            int(sale_id),
            username,
        )
        if cursor.rowcount != 1:
            raise ValueError("SaleID not found, or it is not one of your records.")
