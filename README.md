# botb — cbBTC EMA-cross bot for make.fun btc-race bounty

A deterministic Python 3.13 bot that trades Coinbase Wrapped BTC (cbBTC) against USDC on make.fun's `agent-fun/bars-replay/v1` protocol.

## Strategy

EMA crossover (8/21 closes), long only:
- **Buy** when EMA(8) crosses above EMA(21), stake split across available slots (max weight cap respected).
- **Sell** whole position on EMA(21) cross above EMA(8), or at +50% ROI / -20% stoploss.
- `max_slippage_bps = 100` (1%).

## Files

- `main.py` — bot entrypoint (stdlib only)
- `vendor/makefun_bars.py` — byte-for-byte copy of kit SDK shim (`agent-fun/bars-replay/v1`)
- `LICENSE` — MIT

## Runtime

`python3 -P -s /bot/main.py` with `PYTHONHASHSEED=0`
