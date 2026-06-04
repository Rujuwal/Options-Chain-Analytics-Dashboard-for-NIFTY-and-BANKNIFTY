CREATE TABLE IF NOT EXISTS option_chain (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    symbol TEXT NOT NULL,
    expiry TEXT NOT NULL,
    spot_price REAL NOT NULL,
    strike REAL NOT NULL,
    option_type TEXT NOT NULL CHECK (option_type IN ('CE', 'PE')),
    last_price REAL NOT NULL,
    open_interest INTEGER NOT NULL,
    change_in_oi INTEGER NOT NULL,
    volume INTEGER NOT NULL,
    implied_volatility REAL NOT NULL,
    risk_free_rate REAL NOT NULL DEFAULT 0.065,
    delta REAL,
    gamma REAL,
    theta REAL,
    vega REAL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (timestamp, symbol, expiry, strike, option_type)
);

CREATE INDEX IF NOT EXISTS idx_option_chain_snapshot
ON option_chain (symbol, expiry, timestamp);

CREATE INDEX IF NOT EXISTS idx_option_chain_strike
ON option_chain (symbol, expiry, strike, option_type);
