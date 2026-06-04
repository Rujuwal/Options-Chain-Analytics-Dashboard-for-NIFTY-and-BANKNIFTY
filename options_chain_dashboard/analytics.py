"""Core analytics for option-chain snapshots."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .black_scholes import calculate_greeks

REQUIRED_COLUMNS = {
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
}


def normalize_option_chain(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalize raw option-chain records."""

    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        missing_text = ", ".join(sorted(missing))
        raise ValueError(f"Missing required columns: {missing_text}")

    df = frame.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["expiry"] = pd.to_datetime(df["expiry"]).dt.normalize()
    df["symbol"] = df["symbol"].astype(str).str.upper().str.strip()
    df["option_type"] = df["option_type"].astype(str).str.upper().str.strip()

    numeric_columns = [
        "spot_price",
        "strike",
        "last_price",
        "open_interest",
        "change_in_oi",
        "volume",
        "implied_volatility",
    ]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    if "risk_free_rate" not in df.columns:
        df["risk_free_rate"] = 0.065
    df["risk_free_rate"] = pd.to_numeric(df["risk_free_rate"], errors="coerce").fillna(0.065)

    df = df.dropna(subset=["spot_price", "strike", "open_interest", "implied_volatility"])
    df = df[df["option_type"].isin(["CE", "PE"])]
    df["open_interest"] = df["open_interest"].clip(lower=0).round().astype(int)
    df["volume"] = df["volume"].fillna(0).clip(lower=0).round().astype(int)
    df["change_in_oi"] = df["change_in_oi"].fillna(0).round().astype(int)
    df["last_price"] = df["last_price"].fillna(0.0).clip(lower=0)

    return df.sort_values(["timestamp", "symbol", "expiry", "strike", "option_type"]).reset_index(drop=True)


def add_greeks(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate Black-Scholes Greeks for each option row."""

    df = normalize_option_chain(frame)
    expiry_close = df["expiry"] + pd.Timedelta(hours=15, minutes=30)
    minutes_to_expiry = (expiry_close - df["timestamp"]).dt.total_seconds() / 60.0
    df["years_to_expiry"] = np.maximum(minutes_to_expiry / (365.0 * 24.0 * 60.0), 1.0 / 365.0)
    df["iv_decimal"] = np.where(df["implied_volatility"] > 1.0, df["implied_volatility"] / 100.0, df["implied_volatility"])

    greek_rows = [
        calculate_greeks(
            spot=row.spot_price,
            strike=row.strike,
            years_to_expiry=row.years_to_expiry,
            risk_free_rate=row.risk_free_rate,
            volatility=row.iv_decimal,
            option_type=row.option_type,
        )
        for row in df.itertuples(index=False)
    ]
    df["delta"] = [item.delta for item in greek_rows]
    df["gamma"] = [item.gamma for item in greek_rows]
    df["theta"] = [item.theta for item in greek_rows]
    df["vega"] = [item.vega for item in greek_rows]

    return df.drop(columns=["iv_decimal"])


def latest_snapshot(frame: pd.DataFrame, symbol: str | None = None, expiry: str | None = None) -> pd.DataFrame:
    """Return the latest timestamp slice, optionally filtered by symbol and expiry."""

    df = normalize_option_chain(frame)
    if symbol:
        df = df[df["symbol"] == symbol.upper()]
    if expiry:
        df = df[df["expiry"] == pd.to_datetime(expiry).normalize()]
    if df.empty:
        return df
    latest_ts = df["timestamp"].max()
    return df[df["timestamp"] == latest_ts].copy()


def calculate_pcr(snapshot: pd.DataFrame) -> dict[str, float]:
    """Calculate OI, change-in-OI, and volume PCR."""

    ce = snapshot[snapshot["option_type"] == "CE"]
    pe = snapshot[snapshot["option_type"] == "PE"]

    call_oi = ce["open_interest"].sum()
    put_oi = pe["open_interest"].sum()
    call_change = ce["change_in_oi"].clip(lower=0).sum()
    put_change = pe["change_in_oi"].clip(lower=0).sum()
    call_volume = ce["volume"].sum()
    put_volume = pe["volume"].sum()

    return {
        "pcr_oi": float(put_oi / call_oi) if call_oi else 0.0,
        "pcr_change_oi": float(put_change / call_change) if call_change else 0.0,
        "pcr_volume": float(put_volume / call_volume) if call_volume else 0.0,
        "call_oi": float(call_oi),
        "put_oi": float(put_oi),
    }


def pcr_signal(pcr_value: float) -> str:
    """Classify PCR into a simple market-bias label."""

    if pcr_value >= 1.25:
        return "Bullish"
    if pcr_value <= 0.75:
        return "Bearish"
    return "Neutral"


def max_pain(snapshot: pd.DataFrame) -> float:
    """Return the strike with the lowest total option-writer payout."""

    if snapshot.empty:
        return float("nan")

    strikes = np.sort(snapshot["strike"].unique())
    call_rows = snapshot[snapshot["option_type"] == "CE"][["strike", "open_interest"]].to_numpy()
    put_rows = snapshot[snapshot["option_type"] == "PE"][["strike", "open_interest"]].to_numpy()

    payouts = []
    for settlement in strikes:
        call_loss = np.maximum(settlement - call_rows[:, 0], 0) * call_rows[:, 1] if len(call_rows) else 0
        put_loss = np.maximum(put_rows[:, 0] - settlement, 0) * put_rows[:, 1] if len(put_rows) else 0
        payouts.append((settlement, float(np.sum(call_loss) + np.sum(put_loss))))

    return float(min(payouts, key=lambda item: item[1])[0])


def iv_rank_percentile(history: pd.DataFrame, snapshot: pd.DataFrame) -> dict[str, float]:
    """Calculate IV Rank and IV Percentile from historical snapshot averages."""

    if history.empty or snapshot.empty:
        return {"current_iv": 0.0, "iv_rank": 0.0, "iv_percentile": 0.0}

    hist = normalize_option_chain(history)
    keys = ["timestamp", "symbol", "expiry"]
    average_iv = hist.groupby(keys, as_index=False)["implied_volatility"].mean()

    current_iv = float(snapshot["implied_volatility"].mean())
    min_iv = float(average_iv["implied_volatility"].min())
    max_iv = float(average_iv["implied_volatility"].max())
    iv_rank = ((current_iv - min_iv) / (max_iv - min_iv) * 100.0) if max_iv > min_iv else 0.0
    iv_percentile = float((average_iv["implied_volatility"] <= current_iv).mean() * 100.0)

    return {
        "current_iv": current_iv,
        "iv_rank": float(np.clip(iv_rank, 0, 100)),
        "iv_percentile": iv_percentile,
    }


def support_resistance(snapshot: pd.DataFrame, top_n: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return put-supported and call-resistance strikes."""

    pe = snapshot[snapshot["option_type"] == "PE"].copy()
    ce = snapshot[snapshot["option_type"] == "CE"].copy()

    support = pe.assign(score=pe["open_interest"] + pe["change_in_oi"].clip(lower=0) * 2)
    resistance = ce.assign(score=ce["open_interest"] + ce["change_in_oi"].clip(lower=0) * 2)

    support_cols = ["strike", "open_interest", "change_in_oi", "volume", "implied_volatility", "score"]
    resistance_cols = support_cols

    return (
        support.sort_values("score", ascending=False)[support_cols].head(top_n).reset_index(drop=True),
        resistance.sort_values("score", ascending=False)[resistance_cols].head(top_n).reset_index(drop=True),
    )


def expected_expiry_range(snapshot: pd.DataFrame) -> dict[str, float]:
    """Estimate one-standard-deviation expiry range using average ATM IV."""

    if snapshot.empty:
        return {"spot": 0.0, "expected_move": 0.0, "lower": 0.0, "upper": 0.0}

    spot = float(snapshot["spot_price"].iloc[0])
    atm_distance = (snapshot["strike"] - spot).abs()
    near_atm = snapshot[atm_distance <= atm_distance.quantile(0.25)]
    avg_iv = float(near_atm["implied_volatility"].mean()) / 100.0
    expiry_close = pd.to_datetime(snapshot["expiry"].iloc[0]) + pd.Timedelta(hours=15, minutes=30)
    years_to_expiry = max((expiry_close - pd.to_datetime(snapshot["timestamp"].iloc[0])).total_seconds() / (365 * 24 * 3600), 1 / 365)
    expected_move = spot * avg_iv * np.sqrt(years_to_expiry)

    return {
        "spot": spot,
        "expected_move": float(expected_move),
        "lower": float(spot - expected_move),
        "upper": float(spot + expected_move),
    }


def strike_oi_matrix(snapshot: pd.DataFrame) -> pd.DataFrame:
    """Create strike-wise CE/PE OI, OI change, volume, IV, and Greeks columns."""

    if snapshot.empty:
        return pd.DataFrame()

    values = [
        "open_interest",
        "change_in_oi",
        "volume",
        "implied_volatility",
        "delta",
        "gamma",
        "theta",
        "vega",
    ]
    matrix = snapshot.pivot_table(index="strike", columns="option_type", values=values, aggfunc="mean")
    matrix.columns = [f"{option_type}_{metric}" for metric, option_type in matrix.columns]
    return matrix.reset_index().sort_values("strike")


def classify_buildup(price_change: float, oi_change: float) -> str:
    """Classify option behavior from price and OI changes."""

    if oi_change >= 0 and price_change >= 0:
        return "Long buildup"
    if oi_change >= 0 and price_change < 0:
        return "Short buildup"
    if oi_change < 0 and price_change < 0:
        return "Long unwinding"
    return "Short covering"


def price_oi_behavior(history: pd.DataFrame, symbol: str, expiry: str, latest_ts: pd.Timestamp | None = None) -> pd.DataFrame:
    """Compare latest option prices with the previous snapshot to label buildup behavior."""

    df = normalize_option_chain(history)
    df = df[(df["symbol"] == symbol.upper()) & (df["expiry"] == pd.to_datetime(expiry).normalize())]
    if df.empty:
        return pd.DataFrame()

    if latest_ts is None:
        latest_ts = df["timestamp"].max()
    timestamps = sorted(df["timestamp"].unique())
    latest_index = timestamps.index(np.datetime64(latest_ts)) if np.datetime64(latest_ts) in timestamps else len(timestamps) - 1
    if latest_index == 0:
        current = df[df["timestamp"] == timestamps[latest_index]].copy()
        current["price_change"] = 0.0
        current["oi_change_period"] = current["change_in_oi"]
    else:
        previous_ts = timestamps[latest_index - 1]
        current = df[df["timestamp"] == timestamps[latest_index]].copy()
        previous = df[df["timestamp"] == previous_ts][["strike", "option_type", "last_price", "open_interest"]]
        current = current.merge(previous, on=["strike", "option_type"], how="left", suffixes=("", "_prev"))
        current["price_change"] = current["last_price"] - current["last_price_prev"].fillna(current["last_price"])
        current["oi_change_period"] = current["open_interest"] - current["open_interest_prev"].fillna(current["open_interest"])

    current["behavior"] = [
        classify_buildup(price_change, oi_change)
        for price_change, oi_change in zip(current["price_change"], current["oi_change_period"])
    ]

    return current[
        [
            "strike",
            "option_type",
            "last_price",
            "price_change",
            "open_interest",
            "oi_change_period",
            "volume",
            "behavior",
        ]
    ].sort_values(["option_type", "strike"])


def dashboard_summary(history: pd.DataFrame, symbol: str, expiry: str) -> dict[str, object]:
    """Create a compact summary used by Streamlit and tests."""

    hist = add_greeks(history)
    snapshot = latest_snapshot(hist, symbol=symbol, expiry=expiry)
    pcr = calculate_pcr(snapshot)
    iv = iv_rank_percentile(hist, snapshot)
    support, resistance = support_resistance(snapshot)
    range_data = expected_expiry_range(snapshot)

    return {
        "snapshot": snapshot,
        "pcr": pcr,
        "pcr_signal": pcr_signal(pcr["pcr_oi"]),
        "iv": iv,
        "max_pain": max_pain(snapshot),
        "support": support,
        "resistance": resistance,
        "expected_range": range_data,
        "strike_matrix": strike_oi_matrix(snapshot),
        "behavior": price_oi_behavior(hist, symbol=symbol, expiry=expiry),
    }
