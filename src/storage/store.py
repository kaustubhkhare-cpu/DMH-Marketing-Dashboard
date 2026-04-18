"""
SQLite-backed data store.

The entire normalized dataset lives in one `ad_data` table.
Uploads are tracked in an `uploads` table for audit purposes.

Design choice: SQLite via pandas read_sql/to_sql for simplicity.
No ORM — raw SQL queries keep it fast and dependency-free.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from config import DB_PATH
from src.normalizer.schema import NORMALIZED_COLUMNS


_CREATE_AD_DATA = """
CREATE TABLE IF NOT EXISTS ad_data (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    date              DATE    NOT NULL,
    platform          TEXT    NOT NULL,
    campaign_id       TEXT,
    campaign_name     TEXT,
    ad_set_id         TEXT,
    ad_set_name       TEXT,
    ad_id             TEXT,
    ad_name           TEXT,
    account_id        TEXT,
    account_name      TEXT,
    objective         TEXT,
    spend             REAL    DEFAULT 0,
    impressions       REAL    DEFAULT 0,
    clicks            REAL    DEFAULT 0,
    reach             REAL,
    frequency         REAL,
    conversions       REAL    DEFAULT 0,
    conversion_value  REAL    DEFAULT 0,
    uploaded_at       DATETIME DEFAULT CURRENT_TIMESTAMP
)
"""

_CREATE_UPLOADS = """
CREATE TABLE IF NOT EXISTS uploads (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    platform         TEXT    NOT NULL,
    filename         TEXT    NOT NULL,
    row_count        INTEGER,
    date_start       DATE,
    date_end         DATE,
    uploaded_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    status           TEXT
)
"""

_UNIQUE_INDEX = """
CREATE UNIQUE INDEX IF NOT EXISTS idx_ad_data_key
ON ad_data (date, platform, campaign_name, ad_set_name)
"""


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH), detect_types=sqlite3.PARSE_DECLTYPES)
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    """Create tables if they don't exist. Safe to call on every app start."""
    with _conn() as con:
        con.execute(_CREATE_AD_DATA)
        con.execute(_CREATE_UPLOADS)
        try:
            con.execute(_UNIQUE_INDEX)
        except sqlite3.OperationalError:
            pass  # index already exists


def save_data(df: pd.DataFrame, platform: str, filename: str) -> dict:
    """
    Upsert normalized DataFrame into ad_data.
    Newer upload wins on (date, platform, campaign_name, ad_set_name) key.
    Returns a summary dict.
    """
    init_db()

    if df.empty:
        return {"rows_written": 0, "date_start": None, "date_end": None}

    # Ensure only normalized columns are written
    write_cols = [c for c in NORMALIZED_COLUMNS if c in df.columns]
    df_write = df[write_cols].copy()
    df_write["date"] = df_write["date"].dt.strftime("%Y-%m-%d")

    rows_written = 0
    with _conn() as con:
        for _, row in df_write.iterrows():
            placeholders = ", ".join(["?"] * len(write_cols))
            col_names = ", ".join(write_cols)
            update_set = ", ".join(
                f"{c} = excluded.{c}"
                for c in write_cols
                if c not in ("date", "platform", "campaign_name", "ad_set_name")
            )
            sql = f"""
                INSERT INTO ad_data ({col_names})
                VALUES ({placeholders})
                ON CONFLICT(date, platform, campaign_name, ad_set_name)
                DO UPDATE SET {update_set}, uploaded_at = CURRENT_TIMESTAMP
            """
            try:
                con.execute(sql, [row[c] for c in write_cols])
                rows_written += 1
            except sqlite3.Error:
                pass  # skip malformed rows

        # Log the upload
        date_start = df["date"].min().strftime("%Y-%m-%d") if not df.empty else None
        date_end = df["date"].max().strftime("%Y-%m-%d") if not df.empty else None
        con.execute(
            "INSERT INTO uploads (platform, filename, row_count, date_start, date_end, status) VALUES (?,?,?,?,?,?)",
            (platform, filename, rows_written, date_start, date_end, "success"),
        )

    return {
        "rows_written": rows_written,
        "date_start": date_start,
        "date_end": date_end,
    }


def load_data(
    platform: str | None = None,
    date_start: str | None = None,
    date_end: str | None = None,
) -> pd.DataFrame:
    """
    Load normalized data from SQLite.
    Returns an empty DataFrame if no data exists.
    """
    init_db()

    conditions = []
    params: list = []

    if platform:
        conditions.append("platform = ?")
        params.append(platform)
    if date_start:
        conditions.append("date >= ?")
        params.append(date_start)
    if date_end:
        conditions.append("date <= ?")
        params.append(date_end)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"SELECT {', '.join(NORMALIZED_COLUMNS)} FROM ad_data {where} ORDER BY date"

    try:
        with _conn() as con:
            df = pd.read_sql_query(sql, con, params=params, parse_dates=["date"])
        return df
    except Exception:
        return pd.DataFrame(columns=NORMALIZED_COLUMNS)


def get_date_range() -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """Return (earliest_date, latest_date) of all data in the store."""
    init_db()
    try:
        with _conn() as con:
            row = con.execute("SELECT MIN(date), MAX(date) FROM ad_data").fetchone()
        if row and row[0]:
            return pd.Timestamp(row[0]), pd.Timestamp(row[1])
    except Exception:
        pass
    return None, None


def get_upload_log() -> pd.DataFrame:
    """Return upload history for the audit log."""
    init_db()
    try:
        with _conn() as con:
            return pd.read_sql_query(
                "SELECT * FROM uploads ORDER BY uploaded_at DESC LIMIT 50", con
            )
    except Exception:
        return pd.DataFrame()


def delete_platform_data(platform: str) -> int:
    """Delete all data for a platform. Returns number of rows deleted."""
    init_db()
    with _conn() as con:
        cur = con.execute("DELETE FROM ad_data WHERE platform = ?", (platform,))
        return cur.rowcount


def clear_all_data() -> None:
    """Wipe the entire ad_data table."""
    init_db()
    with _conn() as con:
        con.execute("DELETE FROM ad_data")
        con.execute("DELETE FROM uploads")
