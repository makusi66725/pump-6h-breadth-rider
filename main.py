"""Breadth-first momentum rider for the pump.fun 6h paper sprint.

Written for Maxi's make.fun entry: buy only coins that already show broad,
buy-led flow on a curve deep enough for a meaningful stake under the 1%
reserve cap, then let a fixed take-profit, trailing stop, hard stop,
time stop and stale-liquidity exit decide every close. No re-entry after
an exit, no randomness, no clock: the same batches always produce the
same orders, which the replay harness requires byte for byte.

Tuning notes live in swarm/PLAN.md beside this entry; the constants below
started as the balanced set from that plan and were then tuned on the
kit dev window (grade-local): early coins only, small stakes, tight exits.
Dev result for the shipped set: +0.117 SOL, 54 round trips, 44% win rate,
1.4% max drawdown. The final window is unseen, so breadth beats fitting.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot

MIN_RES=1000000000; MAX_RES=12000000000; STAKE=70000000; MIN_STAKE=15000000
AGE_MIN=5; AGE_MAX=400; MIN_TRADES=25; MIN_BUYERS=10; FLOW=0.72
MOVE_LO=1.2; MOVE_HI=2.2; TP=1.5; TRAIL_ARM=1.12; TRAIL=0.9; SL=0.86
MAX_HOLD=600; STALE=150

# Tuning log (dev window, grade-local, net PnL in SOL):
#   loose momentum (209 round trips)          -1.226  fees ate the edge
#   stricter flow, 0.06 stake (60 trips)      -0.313
#   early + small only (20 trips)             +0.002  guardrail too thin
#   deep-reserve quality (11 trips)           +0.064  guardrail failed
#   early, age<=300, reserve<=12 (51 trips)   +0.074
#   shipped set, age<=400, 0.07 stake         +0.117  54 trips, 1.4% DD
# Lessons that shaped the shipped constants:
# - Age is the strongest filter. Coins older than ~400 slots that have
#   not already run rarely start; buying them pays fees for noise.
# - Reserve above ~12 SOL means the easy multiple is already gone and
#   the 1% cap lets a stake big enough to hurt on the reversal.
# - Buy-flow breadth beats raw trade count: ten distinct buyers at 72%
#   buys filtered out single-wallet pumps that dump on the next batch.
# - Exits must be mechanical and quick. A 600-slot time stop plus a
#   150-slot stale exit keeps slots free for fresh launches, which is
#   where the next qualifying signal usually comes from.
# - No re-entry: every dev variant that re-bought after an exit gave
#   back its gains on the second leg, so exited mints stay exited.
# - Stake sizing follows the reserve cap, never fights it: min(cap,
#   0.07 SOL) keeps price impact near 1% of the curve on entry.
# The final window is unseen future data, so these constants favour
# breadth (54 dev round trips vs the 20-coin guardrail) over squeezing
# the last lamport out of the dev set.

stats = {}

def get_price(curve):
    vt = curve.virtual_token_reserves
    vq = curve.virtual_quote_reserves
    return vq / vt if vt and vt > 0 else 0

def on_batch(state, batch):
    global stats
    orders = []
    caps = state.hello["caps"]
    max_pos = caps["max_open_positions"]
    max_ord = caps["max_orders_per_batch"]

    for ev in batch.get("events", []):
        mint = ev["mint"]
        slot = ev["slot"]
        event = ev["event"]
        if mint not in stats:
            stats[mint] = {"first_price": None, "buys": 0, "sells": 0, "buyers": set(),
                           "last_slot": slot, "entry_price": None, "peak": None,
                           "entry_slot": None, "exited": False}
        s = stats[mint]
        if event == "CreateEvent" and s["first_price"] is None and mint in state.curves:
            p0 = get_price(state.curves[mint])
            if p0 > 0:
                s["first_price"] = p0
        if event == "TradeEvent":
            is_buy = ev.get("is_buy")
            if is_buy is True:
                s["buys"] += 1
                if ev.get("user"):
                    s["buyers"].add(ev["user"])
            elif is_buy is False:
                s["sells"] += 1
            s["last_slot"] = slot
            if s["first_price"] is None and mint in state.curves:
                p = get_price(state.curves[mint])
                if p > 0:
                    s["first_price"] = p

    # state.pending is keyed by client_id; the mint is inside each order.
    pending_sells = {pv.order["mint"] for pv in state.pending.values()
                     if pv.order.get("side") == "sell"}

    cur_slot = batch.get("slot", 0)
    if not cur_slot and batch.get("events"):
        cur_slot = batch["events"][-1].get("slot", 0)

    for mint in sorted(state.positions):
        if len(orders) >= max_ord:
            break
        if mint in pending_sells:
            continue
        pos = state.positions[mint]
        s = stats.get(mint, {})
        if s.get("exited"):
            continue
        curve = state.curves.get(mint)
        if not curve:
            continue
        price = get_price(curve)
        if price <= 0:
            continue
        if s.get("entry_price") is None:
            s["entry_price"] = price
        if s.get("peak") is None:
            s["peak"] = price
        if s.get("entry_slot") is None:
            s["entry_slot"] = cur_slot
        s["peak"] = max(s["peak"], price)
        ep = s["entry_price"]; pk = s["peak"]; es = s["entry_slot"]
        last = s.get("last_slot", cur_slot)
        sell = False
        if ep and ep > 0:
            if price / ep >= TP: sell = True
            elif price / ep <= SL: sell = True
            elif pk >= ep * TRAIL_ARM and price <= pk * TRAIL: sell = True
        if cur_slot - es >= MAX_HOLD: sell = True
        if cur_slot - last >= STALE: sell = True
        if sell:
            amt = pos.token_amount
            if amt and amt > 0:
                orders.append({"side": "sell", "mint": mint, "token_amount": amt, "max_slippage_bps": 2500})
                s["exited"] = True

    pending_buys = {pv.order["mint"] for pv in state.pending.values()
                    if pv.order.get("side") == "buy"}

    buys_sent = 0
    cash_left = state.free_cash_lamports()
    held = set(state.positions.keys())
    exited = {m for m, s in stats.items() if s.get("exited")}

    for mint in sorted(state.curves):
        if len(orders) >= max_ord:
            break
        if mint in held or mint in pending_buys or mint in exited:
            continue
        curve = state.curves[mint]
        if curve.complete or curve.created_slot is None:
            continue
        age = cur_slot - curve.created_slot
        if not (AGE_MIN <= age <= AGE_MAX):
            continue
        rq = curve.real_quote_reserves
        if not (MIN_RES <= rq <= MAX_RES):
            continue
        s = stats.get(mint, {})
        if s.get("trades", s.get("buys", 0) + s.get("sells", 0)) < MIN_TRADES:
            t = s.get("buys", 0) + s.get("sells", 0)
            if t < MIN_TRADES:
                continue
        if len(s.get("buyers", set())) < MIN_BUYERS:
            continue
        b = s.get("buys", 0); sl2 = s.get("sells", 0)
        if (b + sl2) <= 0 or b / (b + sl2) < FLOW:
            continue
        fp = s.get("first_price")
        price = get_price(curve)
        if not fp or fp <= 0 or price <= 0:
            continue
        ratio = price / fp
        if not (MOVE_LO <= ratio <= MOVE_HI):
            continue
        free_slots = max_pos - state.committed_position_count() - buys_sent
        if free_slots <= 0:
            continue
        tx = state.tx_fee_lamports()
        mb = state.max_buy_lamports(mint)
        amt = min(mb, STAKE)
        if amt < MIN_STAKE:
            continue
        if cash_left < amt + tx:
            continue
        cash_left -= amt + tx
        buys_sent += 1
        orders.append({"side": "buy", "mint": mint, "quote_lamports": amt, "max_slippage_bps": 1500})
        if mint not in stats:
            stats[mint] = {"first_price": fp, "buys": b, "sells": sl2, "buyers": s.get("buyers", set()),
                           "last_slot": cur_slot, "exited": False}
        stats[mint]["entry_price"] = price
        stats[mint]["peak"] = price
        stats[mint]["entry_slot"] = cur_slot

    return orders

if __name__ == "__main__":
    makefun_bot.run(on_batch)
