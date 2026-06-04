# Data Dictionary

## option_chain

| Column | Type | Description |
| --- | --- | --- |
| timestamp | datetime | Option-chain snapshot time. |
| symbol | text | Index symbol such as NIFTY or BANKNIFTY. |
| expiry | date | Option contract expiry date. |
| spot_price | real | Underlying index price at snapshot time. |
| strike | real | Option strike price. |
| option_type | text | CE for calls, PE for puts. |
| last_price | real | Last traded option premium. |
| open_interest | integer | Open interest at the snapshot. |
| change_in_oi | integer | Change in open interest from the source feed. |
| volume | integer | Traded volume. |
| implied_volatility | real | Implied volatility in percent. |
| risk_free_rate | real | Annualized risk-free rate used for Greeks. |
| delta | real | Option Delta from Black-Scholes. |
| gamma | real | Option Gamma from Black-Scholes. |
| theta | real | Option Theta per day. |
| vega | real | Option Vega per 1 volatility point. |

## Derived Concepts

| Concept | Meaning |
| --- | --- |
| PCR OI | Put open interest divided by Call open interest. |
| PCR Change OI | Positive Put OI addition divided by positive Call OI addition. |
| IV Rank | Current IV compared with the historical IV range. |
| IV Percentile | Share of historical IV snapshots below current IV. |
| Max Pain | Strike where total option-holder intrinsic value is lowest. |
| Support | Strike with high Put OI or Put OI addition. |
| Resistance | Strike with high Call OI or Call OI addition. |
| Expected Range | One-standard-deviation IV move into expiry. |
