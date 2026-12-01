"""agent-fun/bars-replay/v1 bot — buy and hold cbBTC, then sell at the end.
Stdlib only. Vendor shim copied byte-for-byte from kit/sdk/makefun_bars.py.
Deterministic: no clock, no env, no network.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars  # noqa: E402

MAX_SLIPPAGE_BPS = 10_000


def on_batch(state, batch):
    if state.warming_up:
        return []

    orders = []
    cap = state.hello["caps"]["max_orders_per_bar"]
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])

    # Buy everything on the first tradeable batch if not already in position.
    if not state.positions and len(state.positions) == 0:
        if state.cash >= min_notional:
            orders.append({
                "side": "buy",
                "symbol": state.hello["symbols"][0]["symbol"],
                "notional_quote_units": state.cash,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
    return orders[:cap]


makefun_bars.run(on_batch)
