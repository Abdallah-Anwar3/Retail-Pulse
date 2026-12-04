"""Run sql/schema.sql without SSMS (uses the same .env as the app).

Usage (from the project folder):
    .\\.venv\\Scripts\\python.exe run_schema.py
"""
import os
import re
import sys

import pyodbc
from dotenv import load_dotenv

load_dotenv()

driver = os.environ.get("SQL_DRIVER", "ODBC Driver 18 for SQL Server")
server = os.environ.get("SQL_SERVER", r"localhost\SQLEXPRESS")
auth = os.environ.get("SQL_AUTH", "windows").lower()
trust = os.environ.get("SQL_TRUST_SERVER_CERTIFICATE", "yes")


def connect(database):
    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        "Encrypt=yes",
        f"TrustServerCertificate={trust}",
    ]
    if auth == "windows":
        parts.append("Trusted_Connection=yes")
    else:
        parts.append(f"UID={os.environ['SQL_USERNAME']}")
        parts.append(f"PWD={os.environ['SQL_PASSWORD']}")
    return pyodbc.connect(";".join(parts), timeout=10, autocommit=True)


def main():
    path = os.path.join(os.path.dirname(__file__), "sql", "schema.sql")
    sql = open(path, encoding="utf-8").read()
    batches = [b for b in re.split(r"^\s*GO\s*$", sql, flags=re.M | re.I) if b.strip()]
    conn = connect("master")
    cur = conn.cursor()
    for i, batch in enumerate(batches, 1):
        cur.execute(batch)
        # Drain every result set so the next batch can run.
        while True:
            if cur.description is not None:
                cur.fetchall()
            if not cur.nextset():
                break
    print(f"OK: schema.sql executed ({len(batches)} batches).")
    cur.execute("SELECT COUNT(*) FROM RetailPulseDB.dbo.Users")
    print("Registered users:", cur.fetchone()[0])


if __name__ == "__main__":
    sys.exit(main())
