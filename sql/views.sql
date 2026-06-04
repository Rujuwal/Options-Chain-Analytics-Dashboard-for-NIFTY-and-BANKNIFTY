CREATE VIEW IF NOT EXISTS v_latest_option_chain AS
SELECT oc.*
FROM option_chain oc
JOIN (
    SELECT symbol, expiry, MAX(timestamp) AS latest_timestamp
    FROM option_chain
    GROUP BY symbol, expiry
) latest
    ON oc.symbol = latest.symbol
   AND oc.expiry = latest.expiry
   AND oc.timestamp = latest.latest_timestamp;

CREATE VIEW IF NOT EXISTS v_snapshot_pcr AS
SELECT
    timestamp,
    symbol,
    expiry,
    SUM(CASE WHEN option_type = 'PE' THEN open_interest ELSE 0 END) * 1.0
        / NULLIF(SUM(CASE WHEN option_type = 'CE' THEN open_interest ELSE 0 END), 0) AS pcr_oi,
    SUM(CASE WHEN option_type = 'PE' AND change_in_oi > 0 THEN change_in_oi ELSE 0 END) * 1.0
        / NULLIF(SUM(CASE WHEN option_type = 'CE' AND change_in_oi > 0 THEN change_in_oi ELSE 0 END), 0) AS pcr_change_oi,
    SUM(CASE WHEN option_type = 'PE' THEN volume ELSE 0 END) * 1.0
        / NULLIF(SUM(CASE WHEN option_type = 'CE' THEN volume ELSE 0 END), 0) AS pcr_volume,
    AVG(implied_volatility) AS avg_iv,
    AVG(spot_price) AS spot_price
FROM option_chain
GROUP BY timestamp, symbol, expiry;

CREATE VIEW IF NOT EXISTS v_strike_buildup AS
SELECT
    timestamp,
    symbol,
    expiry,
    strike,
    SUM(CASE WHEN option_type = 'CE' THEN open_interest ELSE 0 END) AS call_oi,
    SUM(CASE WHEN option_type = 'PE' THEN open_interest ELSE 0 END) AS put_oi,
    SUM(CASE WHEN option_type = 'CE' THEN change_in_oi ELSE 0 END) AS call_change_oi,
    SUM(CASE WHEN option_type = 'PE' THEN change_in_oi ELSE 0 END) AS put_change_oi,
    SUM(CASE WHEN option_type = 'CE' THEN volume ELSE 0 END) AS call_volume,
    SUM(CASE WHEN option_type = 'PE' THEN volume ELSE 0 END) AS put_volume,
    AVG(implied_volatility) AS avg_iv
FROM option_chain
GROUP BY timestamp, symbol, expiry, strike;

CREATE VIEW IF NOT EXISTS v_iv_history AS
SELECT
    timestamp,
    symbol,
    expiry,
    AVG(implied_volatility) AS avg_iv,
    MIN(implied_volatility) AS min_strike_iv,
    MAX(implied_volatility) AS max_strike_iv
FROM option_chain
GROUP BY timestamp, symbol, expiry;

CREATE VIEW IF NOT EXISTS v_latest_support_resistance AS
SELECT
    symbol,
    expiry,
    strike,
    call_oi,
    put_oi,
    call_change_oi,
    put_change_oi,
    CASE
        WHEN put_oi + MAX(put_change_oi, 0) * 2 > call_oi + MAX(call_change_oi, 0) * 2 THEN 'Support'
        WHEN call_oi + MAX(call_change_oi, 0) * 2 > put_oi + MAX(put_change_oi, 0) * 2 THEN 'Resistance'
        ELSE 'Balanced'
    END AS zone_type
FROM v_strike_buildup
WHERE timestamp IN (
    SELECT MAX(timestamp)
    FROM option_chain oc
    WHERE oc.symbol = v_strike_buildup.symbol
      AND oc.expiry = v_strike_buildup.expiry
);
