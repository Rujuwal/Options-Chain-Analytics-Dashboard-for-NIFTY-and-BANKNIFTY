"""Black-Scholes Greeks used for option-chain analytics."""

from __future__ import annotations

from dataclasses import dataclass
from math import erf, exp, log, pi, sqrt


@dataclass(frozen=True)
class Greeks:
    delta: float
    gamma: float
    theta: float
    vega: float


def _normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + erf(value / sqrt(2.0)))


def _normal_pdf(value: float) -> float:
    return exp(-0.5 * value * value) / sqrt(2.0 * pi)


def calculate_greeks(
    spot: float,
    strike: float,
    years_to_expiry: float,
    risk_free_rate: float,
    volatility: float,
    option_type: str,
) -> Greeks:
    """Return Delta, Gamma, Theta per day, and Vega per 1 volatility point."""

    if spot <= 0 or strike <= 0:
        return Greeks(0.0, 0.0, 0.0, 0.0)

    years_to_expiry = max(float(years_to_expiry), 1.0 / 365.0)
    volatility = max(float(volatility), 0.0001)
    option_type = option_type.upper()

    sqrt_t = sqrt(years_to_expiry)
    d1 = (log(spot / strike) + (risk_free_rate + 0.5 * volatility**2) * years_to_expiry) / (
        volatility * sqrt_t
    )
    d2 = d1 - volatility * sqrt_t

    if option_type == "CE":
        delta = _normal_cdf(d1)
        theta_annual = (
            -(spot * _normal_pdf(d1) * volatility) / (2.0 * sqrt_t)
            - risk_free_rate * strike * exp(-risk_free_rate * years_to_expiry) * _normal_cdf(d2)
        )
    elif option_type == "PE":
        delta = _normal_cdf(d1) - 1.0
        theta_annual = (
            -(spot * _normal_pdf(d1) * volatility) / (2.0 * sqrt_t)
            + risk_free_rate * strike * exp(-risk_free_rate * years_to_expiry) * _normal_cdf(-d2)
        )
    else:
        raise ValueError("option_type must be CE or PE")

    gamma = _normal_pdf(d1) / (spot * volatility * sqrt_t)
    theta = theta_annual / 365.0
    vega = spot * _normal_pdf(d1) * sqrt_t / 100.0

    return Greeks(delta=delta, gamma=gamma, theta=theta, vega=vega)
