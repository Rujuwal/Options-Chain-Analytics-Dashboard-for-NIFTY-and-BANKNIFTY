from options_chain_dashboard.analytics import (
    calculate_pcr,
    dashboard_summary,
    max_pain,
    normalize_option_chain,
)
from options_chain_dashboard.report import build_report_html
from options_chain_dashboard.synthetic_data import generate_sample_option_chain


def test_normalize_option_chain_accepts_sample_data():
    frame = generate_sample_option_chain(sessions=1)
    normalized = normalize_option_chain(frame)
    assert not normalized.empty
    assert set(normalized["option_type"].unique()) == {"CE", "PE"}


def test_pcr_is_positive_for_sample_snapshot():
    frame = generate_sample_option_chain(sessions=1)
    snapshot_time = frame["timestamp"].max()
    snapshot = frame[frame["timestamp"] == snapshot_time]
    pcr = calculate_pcr(snapshot)
    assert pcr["pcr_oi"] > 0
    assert pcr["pcr_volume"] > 0


def test_max_pain_returns_existing_strike():
    frame = generate_sample_option_chain(sessions=1)
    snapshot_time = frame["timestamp"].max()
    snapshot = frame[frame["timestamp"] == snapshot_time]
    strike = max_pain(snapshot)
    assert strike in set(snapshot["strike"])


def test_dashboard_summary_contains_expected_sections():
    frame = generate_sample_option_chain(sessions=2)
    symbol = "NIFTY"
    expiry = frame[frame["symbol"] == symbol]["expiry"].iloc[0].strftime("%Y-%m-%d")
    summary = dashboard_summary(frame, symbol=symbol, expiry=expiry)
    assert summary["pcr"]["pcr_oi"] > 0
    assert summary["iv"]["iv_percentile"] >= 0
    assert not summary["strike_matrix"].empty


def test_report_html_contains_dashboard_sections():
    frame = generate_sample_option_chain(sessions=2)
    symbol = "NIFTY"
    expiry = frame[frame["symbol"] == symbol]["expiry"].iloc[0].strftime("%Y-%m-%d")
    html = build_report_html(frame, symbol=symbol, expiry=expiry)
    assert "Options Chain Analytics Dashboard" in html
    assert "Strike-wise Open Interest" in html
    assert "Price vs OI Behavior" in html
