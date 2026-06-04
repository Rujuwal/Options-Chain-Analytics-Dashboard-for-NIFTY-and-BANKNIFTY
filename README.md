# Options Chain Analytics Dashboard for NIFTY and BANKNIFTY

Python portfolio project for analyzing NIFTY and BANKNIFTY option-chain behavior across expiries, strikes, open interest, implied volatility, and Greeks.

## Project Overview

This project builds an end-to-end Python analytics workflow:

- Collects or generates option-chain snapshots for NIFTY and BANKNIFTY
- Cleans and stores historical option-chain data in SQLite
- Calculates PCR, IV Rank, IV Percentile, Max Pain, support/resistance zones, volume buildup, expiry range, and Greeks
- Provides an interactive Streamlit dashboard
- Generates a saved Plotly HTML dashboard report that can be opened locally or shared through GitHub

The default pipeline uses realistic sample data, so the project runs without needing live NSE or broker API credentials. A CSV loader is included for real market-data exports.

## Dashboard Questions Answered

- Where is call writing happening?
- Where is put writing happening?
- Is PCR bullish or bearish?
- Is IV rising or falling?
- Which strike has the highest OI buildup?
- What is the likely expiry range?
- How are Delta, Gamma, Theta, and Vega changing near expiry?
- How does price movement compare with OI behavior?

## Tech Stack

- Python
- Pandas
- NumPy
- SQLite
- SQL
- Streamlit
- Plotly
- Pytest

## Project Structure

```text
.
|-- app.py
|-- options_chain_dashboard/
|   |-- analytics.py
|   |-- black_scholes.py
|   |-- database.py
|   |-- pipeline.py
|   |-- report.py
|   `-- synthetic_data.py
|-- sql/
|   |-- schema.sql
|   `-- views.sql
|-- docs/
|   |-- DATA_DICTIONARY.md
|   `-- RESUME_BULLETS.md
|-- tests/
|   `-- test_analytics.py
`-- outputs/
    `-- options_dashboard_report.html
```

## Quick Start

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Generate sample historical option-chain data:

```powershell
python -m options_chain_dashboard.pipeline --sample --db data/options_chain.db
```

Run the Streamlit dashboard:

```powershell
streamlit run app.py
```

Generate a saved HTML dashboard report:

```powershell
python -m options_chain_dashboard.report --db data/options_chain.db --out outputs/options_dashboard_report.html
```

Run tests:

```powershell
pytest
```

## Data Inputs

The pipeline supports two modes:

- `--sample`: creates realistic synthetic snapshots for NIFTY and BANKNIFTY.
- `--csv path/to/file.csv`: loads option-chain data exported from a broker, exchange feed, or data vendor.

Expected CSV columns:

```text
timestamp, symbol, expiry, spot_price, strike, option_type,
last_price, open_interest, change_in_oi, volume,
implied_volatility, risk_free_rate
```

`option_type` should be `CE` or `PE`. `implied_volatility` can be provided as a percent value such as `14.5`.

## Analytics Logic

- **PCR**: total Put OI divided by total Call OI.
- **IV Rank**: current average IV position between historical minimum and maximum IV.
- **IV Percentile**: percentage of historical snapshots with average IV below the current average IV.
- **Max Pain**: strike where total option-writer payout is minimized.
- **Support**: strikes with highest Put OI or Put OI addition.
- **Resistance**: strikes with highest Call OI or Call OI addition.
- **Expected Range**: spot plus/minus one implied-volatility move into expiry.
- **Price vs OI Behavior**:
  - Long buildup: price up and OI up
  - Short buildup: price down and OI up
  - Long unwinding: price down and OI down
  - Short covering: price up and OI down

## Resume Positioning

See `docs/RESUME_BULLETS.md` for ready-to-use resume bullets and interview talking points.
