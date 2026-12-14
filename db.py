"""
Database connection and the three helpers every screen uses.
All SQL in the app goes through run_query, run_change or transaction.
"""
import os
from contextlib import contextmanager

import mysql.connector
import pandas as pd

# The MySQL password is NOT stored in this file, so it never goes to GitHub.
# Put it in local_settings.py (copy local_settings.example.py); that file is in
# .gitignore. Alternatively set the SHH_DB_PASSWORD environment variable.
try:
    from local_settings import DB_PASSWORD
except ImportError:
    DB_PASSWORD = os.environ.get("SHH_DB_PASSWORD", "")

CONFIG = dict(
    host="localhost",
    port=3306,
    user="root",
    password=DB_PASSWORD,
    database="smarthomehub",
)


def get_conn():
    return mysql.connector.connect(**CONFIG)


def run_query(sql, params=()):
    """Run a SELECT and return the rows as a pandas DataFrame."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)
    finally:
        conn.close()


def run_change(sql, params=()):
    """Run one INSERT / UPDATE / DELETE and commit it.
    Returns the new AUTO_INCREMENT id for an insert, otherwise rows affected."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid or cur.rowcount
    finally:
        conn.close()


@contextmanager
def transaction():
    """Several statements that must all succeed or all be undone, e.g.
    a DEVICE row plus its S_CAMERA row.

        with transaction() as cur:
            cur.execute(...)
            new_id = cur.lastrowid
            cur.execute(...)
    """
    conn = get_conn()
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
