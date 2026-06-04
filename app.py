from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from options_chain_dashboard.analytics import dashboard_summary
from options_chain_dashboard.database import load_option_chain, read_option_chain
from options_chain_dashboard.synthetic_data import generate_sample_option_chain

DEFAULT_DB = Path("data/options_chain.db")

st.set_page_config(page_title="Options Chain Analytics", layout="wide")


@st.cache_data(show_spinner=False)
def load_history(db_path: str) -> pd.DataFrame:
    path = Path(db_path)
    if not path.exists():
        sample = generate_sample_option_chain()
        load_option_chain(path, sample)
    return read_option_chain(path)


def metric(label: str, value: object, delta: object | None = None) -> None:
    st.metric(label, value, delta=delta)


st.title("Options Chain Analytics Dashboard")

with st.sidebar:
    db_path = st.text_input("SQLite database", value=str(DEFAULT_DB))
    refresh_sample = st.button("Regenerate sample data", use_container_width=True)
    if refresh_sample:
        sample_frame = generate_sample_option_chain()
        load_option_chain(db_path, sample_frame)
        st.cache_data.clear()

history = load_history(db_path)

symbols = sorted(history["symbol"].unique())
symbol = st.sidebar.selectbox("Symbol", symbols, index=0)
expiries = sorted(history.loc[history["symbol"] == symbol, "expiry"].dt.strftime("%Y-%m-%d").unique())
expiry = st.sidebar.selectbox("Expiry", expiries, index=0)

summary = dashboard_summary(history, symbol=symbol, expiry=expiry)
snapshot = summary["snapshot"]
strike_matrix = summary["strike_matrix"]
behavior = summary["behavior"]
expected_range = summary["expected_range"]
iv = summary["iv"]
pcr = summary["pcr"]

latest_time = snapshot["timestamp"].max()
spot = expected_range["spot"]

top_call_writing = snapshot[snapshot["option_type"] == "CE"].sort_values("change_in_oi", ascending=False).head(1)
top_put_writing = snapshot[snapshot["option_type"] == "PE"].sort_values("change_in_oi", ascending=False).head(1)
call_writing_text = f"{top_call_writing['strike'].iloc[0]:,.0f}" if not top_call_writing.empty else "-"
put_writing_text = f"{top_put_writing['strike'].iloc[0]:,.0f}" if not top_put_writing.empty else "-"

st.caption(f"{symbol} | Expiry {expiry} | Snapshot {pd.Timestamp(latest_time).strftime('%Y-%m-%d %H:%M')}")

col1, col2, col3, col4, col5, col6 = st.columns(6)
with col1:
    metric("Spot", f"{spot:,.2f}")
with col2:
    metric("PCR OI", f"{pcr['pcr_oi']:.2f}", summary["pcr_signal"])
with col3:
    metric("Avg IV", f"{iv['current_iv']:.2f}%")
with col4:
    metric("IV Rank", f"{iv['iv_rank']:.1f}")
with col5:
    metric("Max Pain", f"{summary['max_pain']:,.0f}")
with col6:
    metric("Expected Move", f"+/- {expected_range['expected_move']:,.0f}")

col_a, col_b, col_c = st.columns([1.25, 1.25, 1])
with col_a:
    st.subheader("Call and Put OI")
    oi_chart_data = snapshot[["strike", "option_type", "open_interest"]]
    fig = px.bar(
        oi_chart_data,
        x="strike",
        y="open_interest",
        color="option_type",
        barmode="group",
        color_discrete_map={"CE": "#d04f4f", "PE": "#2a9d74"},
        labels={"open_interest": "Open Interest", "strike": "Strike"},
    )
    fig.update_layout(height=360, legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)

with col_b:
    st.subheader("OI Change")
    change_data = snapshot[["strike", "option_type", "change_in_oi"]]
    fig = px.bar(
        change_data,
        x="strike",
        y="change_in_oi",
        color="option_type",
        barmode="group",
        color_discrete_map={"CE": "#d04f4f", "PE": "#2a9d74"},
        labels={"change_in_oi": "Change in OI", "strike": "Strike"},
    )
    fig.update_layout(height=360, legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)

with col_c:
    st.subheader("Writing Zones")
    zone_frame = pd.DataFrame(
        [
            {"Zone": "Call writing", "Strike": call_writing_text},
            {"Zone": "Put writing", "Strike": put_writing_text},
            {"Zone": "Range low", "Strike": f"{expected_range['lower']:,.0f}"},
            {"Zone": "Range high", "Strike": f"{expected_range['upper']:,.0f}"},
        ]
    )
    st.dataframe(zone_frame, use_container_width=True, hide_index=True)
    st.write("Support")
    st.dataframe(summary["support"], use_container_width=True, hide_index=True)
    st.write("Resistance")
    st.dataframe(summary["resistance"], use_container_width=True, hide_index=True)

tab_oi, tab_iv, tab_greeks, tab_behavior = st.tabs(["Strike Matrix", "IV", "Greeks", "Price vs OI"])

with tab_oi:
    display_columns = [
        column
        for column in [
            "strike",
            "CE_open_interest",
            "PE_open_interest",
            "CE_change_in_oi",
            "PE_change_in_oi",
            "CE_volume",
            "PE_volume",
        ]
        if column in strike_matrix.columns
    ]
    st.dataframe(strike_matrix[display_columns], use_container_width=True, hide_index=True)

with tab_iv:
    iv_data = snapshot.sort_values("strike")
    fig = px.line(
        iv_data,
        x="strike",
        y="implied_volatility",
        color="option_type",
        markers=True,
        color_discrete_map={"CE": "#d04f4f", "PE": "#2a9d74"},
        labels={"implied_volatility": "IV %", "strike": "Strike"},
    )
    fig.update_layout(height=420, legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)

with tab_greeks:
    greek_choice = st.segmented_control("Greek", ["delta", "gamma", "theta", "vega"], default="delta")
    greek_data = snapshot.sort_values("strike")
    fig = px.line(
        greek_data,
        x="strike",
        y=greek_choice,
        color="option_type",
        markers=True,
        color_discrete_map={"CE": "#d04f4f", "PE": "#2a9d74"},
        labels={greek_choice: greek_choice.title(), "strike": "Strike"},
    )
    fig.update_layout(height=420, legend_title_text="")
    st.plotly_chart(fig, use_container_width=True)

with tab_behavior:
    if behavior.empty:
        st.info("Need at least two snapshots for behavior labels.")
    else:
        behavior_filter = st.multiselect(
            "Behavior",
            sorted(behavior["behavior"].unique()),
            default=sorted(behavior["behavior"].unique()),
        )
        filtered = behavior[behavior["behavior"].isin(behavior_filter)]
        st.dataframe(filtered, use_container_width=True, hide_index=True)
