"""SQLite persistence for option-chain history."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .analytics import add_greeks

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
VIEWS_PATH = PROJECT_ROOT / "sql" / "views.sql"


def connect(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON;")
    return connection


def initialize_database(db_path: str | Path) -> None:
    with connect(db_path) as connection:
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        connection.executescript(VIEWS_PATH.read_text(encoding="utf-8"))


def load_option_chain(db_path: str | Path, frame: pd.DataFrame) -> int:
    """Normalize, calculate Greeks, and upsert records into SQLite."""

    enriched = add_greeks(frame)
    records = enriched[
        [
            "timestamp",
            "symbol",
            "expiry",
            "spot_price",
            "strike",
            "option_type",
            "last_price",
            "open_interest",
            "change_in_oi",
            "volume",
            "implied_volatility",
            "risk_free_rate",
            "delta",
            "gamma",
            "theta",
            "vega",
        ]
    ].copy()
    records["timestamp"] = records["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    records["expiry"] = records["expiry"].dt.strftime("%Y-%m-%d")

    with connect(db_path) as connection:
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        rows = list(records.itertuples(index=False, name=None))
        connection.executemany(
            """
            INSERT INTO option_chain (
                timestamp, symbol, expiry, spot_price, strike, option_type,
                last_price, open_interest, change_in_oi, volume,
                implied_volatility, risk_free_rate, delta, gamma, theta, vega
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(timestamp, symbol, expiry, strike, option_type) DO UPDATE SET
                spot_price = excluded.spot_price,
                last_price = excluded.last_price,
                open_interest = excluded.open_interest,
                change_in_oi = excluded.change_in_oi,
                volume = excluded.volume,
                implied_volatility = excluded.implied_volatility,
                risk_free_rate = excluded.risk_free_rate,
                delta = excluded.delta,
                gamma = excluded.gamma,
                theta = excluded.theta,
                vega = excluded.vega
            """,
            rows,
        )
        connection.executescript(VIEWS_PATH.read_text(encoding="utf-8"))
    return len(records)


def read_option_chain(db_path: str | Path) -> pd.DataFrame:
    with connect(db_path) as connection:
        frame = pd.read_sql_query("SELECT * FROM option_chain", connection)
    if frame.empty:
        return frame
    frame["timestamp"] = pd.to_datetime(frame["timestamp"])
    frame["expiry"] = pd.to_datetime(frame["expiry"])
    return frame


def read_view(db_path: str | Path, view_name: str) -> pd.DataFrame:
    with connect(db_path) as connection:
        return pd.read_sql_query(f"SELECT * FROM {view_name}", connection)
