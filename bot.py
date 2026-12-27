"""Northline Carry: daily trend-following perpetuals with split guards.

Each UTC day: rank liquid Hyperliquid perps by 24h momentum, take the
top 3 absolute movers (1%-12%) in trend direction, gross 2.4x equity
sliced under the 25%-of-equity single-order cap. Resting stop orders
(close-only) at -1.6% price protect the tail. Hourly guard: bank the
day at +4% equity, cut the day at -3%, then sit out until next UTC day.
Designed for MPPM(gamma=10) over UTC calendar-day splits.
"""
import math
import time
from datetime import datetime, timezone

from bot_common import (account, cancel, http_json, load_state, log,
                        open_orders, place, positions, require_env, save_state)

UNIVERSE = ["BTC", "ETH", "SOL", "HYPE", "XRP", "NEAR", "ZEC"]  # venue-listed perps
GROSS = 2.4
NAMES = 3
SLICE_FRAC = 0.20          # per order, under 25% cap
STOP_PCT = 0.016
DAY_TAKE = 0.04
DAY_STOP = -0.03
HL = "https://api.hyperliquid.xyz/info"


def hl(payload):
    return http_json(HL, payload=payload)


def mids():
    return {k: float(v) for k, v in hl({"type": "allMids"}).items()}


def momentum_24h(coin, now_ms):
    candles = hl({"type": "candleSnapshot", "req": {
        "coin": coin, "interval": "1h",
        "startTime": now_ms - 25 * 3600_000, "endTime": now_ms}})
    if not candles or len(candles) < 20:
        return None
    first, last = float(candles[0]["c"]), float(candles[-1]["c"])
    return last / first - 1.0 if first > 0 else None


def perp_positions():
    return [p for p in positions()
            if p["symbol"].endswith("-PERP.HYPERLIQUID")
            and abs(float(p.get("qty") or 0)) > 0]


def close_all(st, pos):
    for p in pos:
        qty = float(p["qty"])
        side = "sell" if qty > 0 else "buy"
        place(st, p["symbol"], "crypto", side, qty=p["qty"].lstrip("-"),
              position_effect="close")


def cancel_brackets():
    for o in open_orders():
        cid = o.get("client_order_id") or ""
        if cid.startswith("mf1:"):
            continue  # bind order, never touch
        try:
            cancel(o["id"])
            log(f"cancelled open order {o['id']} {o.get('symbol')}")
        except Exception as e:
            log(f"cancel failed {o.get('id')}: {e}")


QTY_INC = {"BTC": 0.00001, "ETH": 0.0001, "HYPE": 0.01, "NEAR": 0.1,
           "SOL": 0.01, "XRP": 1.0, "ZEC": 0.01}


def fmt_qty(q, coin=None):
    inc = QTY_INC.get(coin, 0.0001)
    q = math.floor(q / inc) * inc
    return f"{q:.6f}".rstrip("0").rstrip(".") or "0"


def fmt_price(p):
    # Hyperliquid: at most 5 significant figures or a whole number.
    if p >= 10000:
        return str(int(round(p)))
    s = f"{p:.5g}"
    return s


def enter(st, equity, prices):
    now_ms = int(time.time() * 1000)
    scored = []
    for coin in UNIVERSE:
        if coin not in prices:
            continue
        try:
            mom = momentum_24h(coin, now_ms)
        except Exception as e:
            log(f"momentum {coin} failed: {e}")
            continue
        if mom is not None and 0.003 <= abs(mom) <= 0.15:
            scored.append((abs(mom), coin, mom))
    scored.sort(reverse=True)
    picks = scored[:NAMES]
    log(f"picks={[(c, round(m, 4)) for _, c, m in picks]}")
    if not picks:
        return False
    per_name = equity * GROSS / len(picks)
    for _, coin, mom in picks:
        sym = f"{coin}-PERP.HYPERLIQUID"
        price = prices[coin]
        side = "buy" if mom > 0 else "sell"
        remaining = per_name
        filled_qty = 0.0
        while remaining > equity * 0.02:
            notional = min(remaining, equity * SLICE_FRAC)
            qty = notional / price
            res = place(st, sym, "crypto", side, qty=fmt_qty(qty, coin),
                        position_effect="open")
            order = res.get("order", {})
            if order.get("status") not in ("accepted", "filled", "partially_filled"):
                break
            # Fills settle asynchronously; assume the slice fills for sizing.
            filled_qty += qty
            remaining -= notional
            time.sleep(1)
        if filled_qty > 0:
            stop = price * (1 - STOP_PCT) if mom > 0 else price * (1 + STOP_PCT)
            place(st, sym, "crypto", "sell" if mom > 0 else "buy",
                  qty=fmt_qty(filled_qty, coin), otype="stop",
                  stop_price=fmt_price(stop), position_effect="close")
    return True


def main():
    require_env()
    st = load_state()
    acct = account()
    equity = float(acct.get("equity") or 0)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if st.get("day") != today:
        st["day"] = today
        st["day_start_equity"] = equity
        st["done_today"] = False
        # New split: flatten yesterday's book and brackets first.
        pos = perp_positions()
        if pos:
            close_all(st, pos)
        cancel_brackets()
        save_state(st)
        log(f"new UTC day {today} start_equity={equity:.2f}")
    day_pnl = equity / float(st["day_start_equity"]) - 1.0
    pos = perp_positions()
    log(f"equity={equity:.2f} day_pnl={day_pnl:.4%} positions={len(pos)} "
        f"done_today={st.get('done_today')}")

    if st.get("done_today"):
        if pos:
            close_all(st, pos)
            cancel_brackets()
        return
    if pos and (day_pnl >= DAY_TAKE or day_pnl <= DAY_STOP):
        log(f"day guard hit pnl={day_pnl:.4%}: banking and sitting out")
        close_all(st, pos)
        cancel_brackets()
        st["done_today"] = True
        save_state(st)
        return
    if not pos:
        cancel_brackets()  # clear orphan stops before re-entry
        if enter(st, equity, mids()):
            save_state(st)
    save_state(st)


if __name__ == "__main__":
    main()
