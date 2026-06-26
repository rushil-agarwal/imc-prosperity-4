from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR = 10000
ASH_AGG_EDGE = 2
ASH_AGG_MAX = 25
ASH_MM_SIZE = 18
ASH_UNWIND = 35
ASH_UNWIND_SZ = 15

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def best(od: OrderDepth):
    if not od.buy_orders or not od.sell_orders:
        return (None, None, None)
    bb = max(od.buy_orders)
    ba = min(od.sell_orders)
    if bb <= 0 or ba <= 0:
        return (None, None, None)
    return (float(bb), float(ba), (bb + ba) / 2.0)

class Trader:

    def bid(self) -> int:
        return 500

    def _load(self, raw: str) -> dict:
        d = {'ash_ema': None, 'p_last_ts': None}
        if not raw:
            return d
        try:
            s = json.loads(raw)
            for k, v in d.items():
                s.setdefault(k, v)
            return s
        except Exception:
            return d

    def _ash(self, od: OrderDepth, pos: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb, ba, mid = best(od)
        if bb is None:
            return orders
        ema = data['ash_ema']
        data['ash_ema'] = mid if ema is None else 0.05 * mid + 0.95 * ema
        lim = LIMITS['ASH_COATED_OSMIUM']
        buy_cap = max(0, lim - pos)
        sell_cap = max(0, lim + pos)
        for ask_px in sorted(od.sell_orders.keys()):
            if ask_px > ASH_FAIR - ASH_AGG_EDGE or buy_cap <= 0:
                break
            qty = -od.sell_orders[ask_px]
            take = min(qty, ASH_AGG_MAX, buy_cap)
            if take > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ask_px, take))
                pos += take
                buy_cap -= take
        for bid_px in sorted(od.buy_orders.keys(), reverse=True):
            if bid_px < ASH_FAIR + ASH_AGG_EDGE or sell_cap <= 0:
                break
            qty = od.buy_orders[bid_px]
            take = min(qty, ASH_AGG_MAX, sell_cap)
            if take > 0:
                orders.append(Order('ASH_COATED_OSMIUM', bid_px, -take))
                pos -= take
                sell_cap -= take
        if pos > ASH_UNWIND and sell_cap > 0:
            unwind = min(ASH_UNWIND_SZ, pos - ASH_UNWIND, sell_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ASH_FAIR + 1, -unwind))
                pos -= unwind
                sell_cap -= unwind
        if pos < -ASH_UNWIND and buy_cap > 0:
            unwind = min(ASH_UNWIND_SZ, -ASH_UNWIND - pos, buy_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ASH_FAIR - 1, unwind))
                pos += unwind
                buy_cap -= unwind
        if buy_cap > 0 and bb < ASH_FAIR:
            mm_px = int(min(bb + 1, ASH_FAIR - 1))
            mm_qty = min(ASH_MM_SIZE, buy_cap)
            if mm_qty > 0 and mm_px > 0:
                orders.append(Order('ASH_COATED_OSMIUM', mm_px, mm_qty))
        if sell_cap > 0 and ba > ASH_FAIR:
            mm_px = int(max(ba - 1, ASH_FAIR + 1))
            mm_qty = min(ASH_MM_SIZE, sell_cap)
            if mm_qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', mm_px, -mm_qty))
        return orders

    def _pepper(self, od: OrderDepth, pos: int, data: dict, ts: int) -> List[Order]:
        orders: List[Order] = []
        bb, ba, mid = best(od)
        if bb is None:
            return orders
        last_ts = data.get('p_last_ts')
        if last_ts is not None and ts < last_ts:
            pass
        data['p_last_ts'] = ts
        lim = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, lim - pos)
        if buy_cap <= 0:
            return orders
        remaining = buy_cap
        for ask_px in sorted(od.sell_orders.keys()):
            if remaining <= 0:
                break
            qty_avail = -od.sell_orders[ask_px]
            take = min(qty_avail, remaining)
            if take > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', int(ask_px), take))
                remaining -= take
        if remaining > 0 and ba is not None and (ba > 0):
            orders.append(Order('INTARIAN_PEPPER_ROOT', int(ba), remaining))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        for product, od in state.order_depths.items():
            pos = state.position.get(product, 0)
            if product == 'INTARIAN_PEPPER_ROOT':
                orders = self._pepper(od, pos, data, state.timestamp)
                if orders:
                    result[product] = orders
        return (result, 0, json.dumps(data))