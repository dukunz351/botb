"""agent-fun/bars-replay/v1 bot — EMA cross (8/21), long only.
Trades cbBTC/USDC minute by minute on make.fun's btc-race bounty.

Runtime: python3 -P -s /bot/main.py  PYTHONHASHSEED=0
Stdlib only. Vendor shim copied byte-for-byte from kit/sdk/makefun_bars.py.
Deterministic: EMA in float64, no clock, no env, seeded random.Random(int(seed)).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars  # noqa: E402

FAST_BARS = 8
SLOW_BARS = 21
MAX_SLIPPAGE_BPS = 100
ROI_NUM = 3   # worth 3/2 of cost -> minimal_roi 50%
ROI_DEN = 2
STOP_NUM = 4  # worth 4/5 of cost -> stoploss -20%
STOP_DEN = 5


class Ema:
    def __init__(self, span):
        self.span = span
        self.warm = []
        self.value = None

    def step(self, close):
        if self.value is not None:
            self.value += (2.0 / (self.span + 1)) * (close - self.value)
            return
        self.warm.append(close)
        if len(self.warm) == self.span:
            self.value = sum(self.warm) / self.span


class Series:
    def __init__(self):
        self.fast = Ema(FAST_BARS)
        self.slow = Ema(SLOW_BARS)
        self.gap = None
        self.now = None
        self.down = False

    def push(self, c):
        self.fast.step(c)
        self.slow.step(c)
        self.gap = self.now
        if self.fast.value is not None and self.slow.value is not None:
            self.now = self.fast.value - self.slow.value
        else:
            self.now = None
        if self.now is None or self.now >= 0:
            self.down = False
        return self


series = {}


def exits(state, symbol, held, signal):
    if signal:
        return True
    price = state.close(symbol)
    if price is None:
        return False
    scale = 10 ** state.hello["capital"]["quote_scale"]
    s = state.symbols.get(symbol)
    qty_scale = s["qty_scale"]
    price_scale = s["price_scale"]
    value = held.qty * price * scale // (10 ** (qty_scale + price_scale))
    if value * ROI_DEN >= held.cost * ROI_NUM:
        return True
    if value * STOP_DEN <= held.cost * STOP_NUM:
        return True
    return False


def on_batch(state, batch):
    cross_up = set()
    fresh = set()
    for bar in batch["bars"]:
        sym = bar["symbol"]
        s = series.get(sym)
        if s is None:
            s = Series()
            series[sym] = s
        fresh.add(sym)
        c = int(bar["c"])
        s.push(c)
        if s.gap is None or s.now is None:
            continue
        if bar.get("v") == "0":
            continue
        if s.now > 0 and s.gap <= 0:
            cross_up.add(sym)
        if s.now < 0 and s.gap >= 0:
            s.down = True

    if state.warming_up:
        return []

    sells = []
    entries = []
    for sym in state.hello["symbols"]:
        sym_name = sym["symbol"]
        if sym_name not in fresh:
            continue
        held = state.positions.get(sym_name)
        if held is not None:
            if exits(state, sym_name, held, series.get(sym_name, Series()).down):
                sells.append({"side": "sell", "symbol": sym_name, "qty": held.qty, "max_slippage_bps": MAX_SLIPPAGE_BPS})
        elif sym_name in cross_up:
            entries.append(sym_name)

    orders = sells[: state.hello["caps"]["max_orders_per_bar"]]
    slots = min(len(state.hello["symbols"]), state.hello["caps"]["max_open_positions"])
    stake = state.equity // slots
    by_weight = (state.hello["caps"]["max_weight_bps"] * state.equity) // 10000
    room = slots - len(state.positions)
    cash = state.cash
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    cap = state.hello["caps"]["max_orders_per_bar"]

    for sym in entries:
        if room <= 0 or len(orders) >= cap:
            break
        slice_amt = stake if stake < by_weight else by_weight
        if cash < slice_amt:
            slice_amt = cash
        if slice_amt == 0 or slice_amt < min_notional:
            break
        orders.append({
            "side": "buy",
            "symbol": sym,
            "notional_quote_units": slice_amt,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        })
        cash -= slice_amt
        room -= 1

    return orders


makefun_bars.run(on_batch)
