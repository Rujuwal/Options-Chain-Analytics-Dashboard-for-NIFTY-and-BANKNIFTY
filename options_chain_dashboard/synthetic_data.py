"""Realistic sample option-chain data for local demos and tests."""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd


def _next_thursday(value: pd.Timestamp) -> pd.Timestamp:
    days_ahead = (3 - value.weekday()) % 7
    if days_ahead == 0 and value.hour >= 15:
        days_ahead = 7
    return (value + pd.Timedelta(days=days_ahead)).normalize()


def _market_timestamps(start: str, sessions: int) -> list[pd.Timestamp]:
    start_ts = pd.Timestamp(start).normalize()
    timestamps: list[pd.Timestamp] = []
    day = start_ts
    while len({stamp.date() for stamp in timestamps}) < sessions:
        if day.weekday() < 5:
            for hour, minute in [(9, 15), (10, 30), (11, 45), (13, 0), (14, 15), (15, 25)]:
                timestamps.append(day + pd.Timedelta(hours=hour, minutes=minute))
        day += pd.Timedelta(days=1)
    return timestamps


def generate_sample_option_chain(
    start: str = "2026-01-05",
    sessions: int = 8,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate repeatable NIFTY and BANKNIFTY option-chain snapshots."""

    rng = np.random.default_rng(seed)
    timestamps = _market_timestamps(start, sessions)
    symbol_config = {
        "NIFTY": {"spot": 22600.0, "step": 50, "width": 12, "base_iv": 13.0},
        "BANKNIFTY": {"spot": 48600.0, "step": 100, "width": 12, "base_iv": 16.0},
    }
    spot_state = {symbol: config["spot"] for symbol, config in symbol_config.items()}
    previous_oi: dict[tuple[str, pd.Timestamp, float, str], int] = {}
    rows: list[dict[str, object]] = []

    for timestamp in timestamps:
        intraday_trend = np.sin(len(rows) / 140.0) * 0.002
        for symbol, config in symbol_config.items():
            spot_state[symbol] *= 1.0 + rng.normal(intraday_trend, 0.0018)
            spot = spot_state[symbol]
            step = config["step"]
            atm = round(spot / step) * step
            expiry = _next_thursday(timestamp)
            strikes = np.arange(atm - config["width"] * step, atm + (config["width"] + 1) * step, step)
            days_to_expiry = max((expiry + pd.Timedelta(hours=15, minutes=30) - timestamp).total_seconds() / 86400.0, 1.0)

            for strike in strikes:
                moneyness = abs(strike - spot) / spot
                iv_smile = config["base_iv"] + moneyness * 210 + rng.normal(0, 0.35)
                time_value = spot * (iv_smile / 100.0) * np.sqrt(days_to_expiry / 365.0) * np.exp(-moneyness * 9)

                for option_type in ["CE", "PE"]:
                    key = (symbol, expiry, float(strike), option_type)
                    distance = (strike - spot) / step
                    if option_type == "CE":
                        intrinsic = max(spot - strike, 0)
                        oi_center = max(distance, 0)
                        writing_bias = 1.0 + max(distance, 0) * 0.14
                    else:
                        intrinsic = max(strike - spot, 0)
                        oi_center = max(-distance, 0)
                        writing_bias = 1.0 + max(-distance, 0) * 0.14

                    base_oi = 180000 * np.exp(-abs(distance) / 8.5) * writing_bias
                    expiry_boost = 1.0 + max(7 - days_to_expiry, 0) * 0.09
                    noisy_oi = int(max(base_oi * expiry_boost + rng.normal(0, 14000), 5000))
                    prev = previous_oi.get(key, noisy_oi)
                    change_in_oi = int(noisy_oi - prev + rng.normal(0, 5500))
                    open_interest = int(max(prev + change_in_oi, 1000))
                    previous_oi[key] = open_interest

                    volume = int(max(abs(change_in_oi) * rng.uniform(0.45, 1.15) + rng.normal(6500, 2200), 200))
                    last_price = max(intrinsic + time_value * rng.uniform(0.82, 1.18), 0.05)

                    rows.append(
                        {
                            "timestamp": timestamp,
                            "symbol": symbol,
                            "expiry": expiry,
                            "spot_price": round(float(spot), 2),
                            "strike": float(strike),
                            "option_type": option_type,
                            "last_price": round(float(last_price), 2),
                            "open_interest": open_interest,
                            "change_in_oi": change_in_oi,
                            "volume": volume,
                            "implied_volatility": round(float(max(iv_smile, 6.0)), 2),
                            "risk_free_rate": 0.065,
                        }
                    )

    return pd.DataFrame(rows)
