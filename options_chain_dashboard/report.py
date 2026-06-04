"""Generate a saved Plotly HTML dashboard report."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.io import to_html

from .analytics import dashboard_summary
from .database import load_option_chain, read_option_chain
from .synthetic_data import generate_sample_option_chain


def _format_number(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}"


def _metric_card(label: str, value: str, note: str = "") -> str:
    return f"""
    <div class="metric-card">
        <span>{label}</span>
        <strong>{value}</strong>
        <small>{note}</small>
    </div>
    """


def _table_html(frame: pd.DataFrame, columns: list[str] | None = None) -> str:
    if frame.empty:
        return "<p class=\"empty\">No records available.</p>"
    display = frame[columns] if columns else frame
    return display.to_html(index=False, classes="data-table", border=0)


def _figure_html(figure: go.Figure) -> str:
    return to_html(figure, include_plotlyjs=False, full_html=False, config={"displayModeBar": False})


def build_report_html(history: pd.DataFrame, symbol: str, expiry: str) -> str:
    summary = dashboard_summary(history, symbol=symbol, expiry=expiry)
    snapshot = summary["snapshot"]
    strike_matrix = summary["strike_matrix"]
    behavior = summary["behavior"]
    expected_range = summary["expected_range"]
    iv = summary["iv"]
    pcr = summary["pcr"]
    latest_time = pd.Timestamp(snapshot["timestamp"].max()).strftime("%Y-%m-%d %H:%M")

    top_call = snapshot[snapshot["option_type"] == "CE"].sort_values("change_in_oi", ascending=False).head(1)
    top_put = snapshot[snapshot["option_type"] == "PE"].sort_values("change_in_oi", ascending=False).head(1)
    call_writing = top_call["strike"].iloc[0] if not top_call.empty else 0
    put_writing = top_put["strike"].iloc[0] if not top_put.empty else 0

    oi_fig = px.bar(
        snapshot,
        x="strike",
        y="open_interest",
        color="option_type",
        barmode="group",
        title="Strike-wise Open Interest",
        color_discrete_map={"CE": "#c94c4c", "PE": "#24966d"},
        labels={"strike": "Strike", "open_interest": "Open Interest", "option_type": "Type"},
    )
    oi_fig.update_layout(height=420, legend_title_text="")

    change_fig = px.bar(
        snapshot,
        x="strike",
        y="change_in_oi",
        color="option_type",
        barmode="group",
        title="Strike-wise OI Change",
        color_discrete_map={"CE": "#c94c4c", "PE": "#24966d"},
        labels={"strike": "Strike", "change_in_oi": "Change in OI", "option_type": "Type"},
    )
    change_fig.update_layout(height=420, legend_title_text="")

    iv_fig = px.line(
        snapshot.sort_values("strike"),
        x="strike",
        y="implied_volatility",
        color="option_type",
        markers=True,
        title="IV Smile",
        color_discrete_map={"CE": "#c94c4c", "PE": "#24966d"},
        labels={"strike": "Strike", "implied_volatility": "IV %", "option_type": "Type"},
    )
    iv_fig.update_layout(height=420, legend_title_text="")

    greek_fig = px.line(
        snapshot.sort_values("strike"),
        x="strike",
        y="delta",
        color="option_type",
        markers=True,
        title="Delta by Strike",
        color_discrete_map={"CE": "#c94c4c", "PE": "#24966d"},
        labels={"strike": "Strike", "delta": "Delta", "option_type": "Type"},
    )
    greek_fig.update_layout(height=420, legend_title_text="")

    history_view = history[(history["symbol"] == symbol) & (history["expiry"] == pd.to_datetime(expiry))]
    pcr_history = (
        history_view.groupby(["timestamp", "option_type"], as_index=False)["open_interest"].sum()
        .pivot(index="timestamp", columns="option_type", values="open_interest")
        .reset_index()
    )
    pcr_history["PCR"] = pcr_history["PE"] / pcr_history["CE"]
    pcr_fig = px.line(
        pcr_history,
        x="timestamp",
        y="PCR",
        markers=True,
        title="PCR Trend",
        labels={"timestamp": "Time", "PCR": "PCR OI"},
    )
    pcr_fig.update_layout(height=360)

    metric_cards = "".join(
        [
            _metric_card("Spot", _format_number(expected_range["spot"], 2), f"{symbol} latest snapshot"),
            _metric_card("PCR OI", f"{pcr['pcr_oi']:.2f}", str(summary["pcr_signal"])),
            _metric_card("Average IV", f"{iv['current_iv']:.2f}%", f"Rank {iv['iv_rank']:.1f}"),
            _metric_card("IV Percentile", f"{iv['iv_percentile']:.1f}%", "Historical snapshots"),
            _metric_card("Max Pain", _format_number(summary["max_pain"]), "Lowest writer payout"),
            _metric_card("Expected Move", f"+/- {_format_number(expected_range['expected_move'])}", "One IV move"),
            _metric_card("Call Writing", _format_number(call_writing), "Highest call OI addition"),
            _metric_card("Put Writing", _format_number(put_writing), "Highest put OI addition"),
        ]
    )

    strike_columns = [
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

    behavior_columns = [
        "strike",
        "option_type",
        "last_price",
        "price_change",
        "open_interest",
        "oi_change_period",
        "volume",
        "behavior",
    ]

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Options Chain Analytics Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f6f7f9;
      --panel: #ffffff;
      --ink: #17202a;
      --muted: #637083;
      --line: #dfe4ea;
      --green: #24966d;
      --red: #c94c4c;
      --blue: #2f6f9f;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: Inter, Segoe UI, Roboto, Arial, sans-serif;
      line-height: 1.45;
    }}
    header {{
      padding: 28px 32px 18px;
      border-bottom: 1px solid var(--line);
      background: var(--panel);
    }}
    header h1 {{
      margin: 0 0 6px;
      font-size: 30px;
      font-weight: 720;
      letter-spacing: 0;
    }}
    header p {{
      margin: 0;
      color: var(--muted);
      font-size: 15px;
    }}
    main {{
      width: min(1440px, calc(100% - 32px));
      margin: 20px auto 48px;
    }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(4, minmax(170px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }}
    .metric-card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
      min-height: 98px;
    }}
    .metric-card span,
    .metric-card small {{
      display: block;
      color: var(--muted);
      font-size: 13px;
    }}
    .metric-card strong {{
      display: block;
      margin: 8px 0 4px;
      font-size: 26px;
      line-height: 1.15;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      margin-bottom: 16px;
    }}
    section {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px;
      overflow-x: auto;
    }}
    section h2 {{
      margin: 2px 0 12px;
      font-size: 18px;
      letter-spacing: 0;
    }}
    .data-table {{
      border-collapse: collapse;
      width: 100%;
      font-size: 13px;
    }}
    .data-table th,
    .data-table td {{
      border-bottom: 1px solid var(--line);
      padding: 8px 10px;
      text-align: right;
      white-space: nowrap;
    }}
    .data-table th {{
      color: var(--muted);
      font-weight: 650;
      background: #fbfcfd;
    }}
    .data-table td:first-child,
    .data-table th:first-child {{
      text-align: left;
    }}
    .empty {{
      color: var(--muted);
    }}
    @media (max-width: 980px) {{
      .metrics,
      .grid {{
        grid-template-columns: 1fr;
      }}
      header {{
        padding: 22px 18px 16px;
      }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Options Chain Analytics Dashboard</h1>
    <p>{symbol} | Expiry {expiry} | Snapshot {latest_time}</p>
  </header>
  <main>
    <div class="metrics">{metric_cards}</div>
    <div class="grid">
      <section>{_figure_html(oi_fig)}</section>
      <section>{_figure_html(change_fig)}</section>
      <section>{_figure_html(iv_fig)}</section>
      <section>{_figure_html(greek_fig)}</section>
      <section>{_figure_html(pcr_fig)}</section>
      <section>
        <h2>Support Zones</h2>
        {_table_html(summary["support"])}
        <h2>Resistance Zones</h2>
        {_table_html(summary["resistance"])}
      </section>
    </div>
    <section>
      <h2>Strike Matrix</h2>
      {_table_html(strike_matrix, strike_columns)}
    </section>
    <section style="margin-top: 16px;">
      <h2>Price vs OI Behavior</h2>
      {_table_html(behavior, behavior_columns)}
    </section>
  </main>
</body>
</html>"""


def ensure_history(db_path: Path) -> pd.DataFrame:
    if not db_path.exists():
        load_option_chain(db_path, generate_sample_option_chain())
    history = read_option_chain(db_path)
    if history.empty:
        load_option_chain(db_path, generate_sample_option_chain())
        history = read_option_chain(db_path)
    return history


def write_report(db_path: str | Path, output_path: str | Path, symbol: str | None = None, expiry: str | None = None) -> Path:
    db = Path(db_path)
    out = Path(output_path)
    history = ensure_history(db)

    selected_symbol = symbol or sorted(history["symbol"].unique())[0]
    expiries = sorted(history.loc[history["symbol"] == selected_symbol, "expiry"].dt.strftime("%Y-%m-%d").unique())
    selected_expiry = expiry or expiries[0]

    html = build_report_html(history, selected_symbol, selected_expiry)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a saved Python dashboard report.")
    parser.add_argument("--db", type=Path, default=Path("data/options_chain.db"), help="SQLite database path.")
    parser.add_argument("--out", type=Path, default=Path("outputs/options_dashboard_report.html"), help="HTML output path.")
    parser.add_argument("--symbol", default=None, help="Optional symbol filter, such as NIFTY.")
    parser.add_argument("--expiry", default=None, help="Optional expiry date, such as 2026-01-08.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    output = write_report(args.db, args.out, symbol=args.symbol, expiry=args.expiry)
    print(f"Saved dashboard report to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
