from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR = 10000
ASH_AGG_MAX = 30
ASH_MM_SIZE = 20
ASH_UNWIND_THRESH = 40
ASH_UNWIND_CHUNK = 20

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

class Trader:

    def bid(self) -> int:
        return 500

    def _load(self, raw: str) -> dict:
        defaults = {'ash_ema': None, 'p_last_ts': None}
        if not raw:
            return defaults
        try:
            d = json.loads(raw)
            for k, v in defaults.items():
                d.setdefault(k, v)
            return d
        except Exception:
            return defaults

    def _best(self, od: OrderDepth):
        if not od.buy_orders or not od.sell_orders:
            return (None, None, None)
        bb = max(od.buy_orders)
        ba = min(od.sell_orders)
        if bb <= 0 or ba <= 0:
            return (None, None, None)
        return (float(bb), float(ba), (bb + ba) / 2.0)

    def _ash(self, od: OrderDepth, pos: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb, ba, mid = self._best(od)
        if bb is None:
            return orders
        ema = data.get('ash_ema')
        data['ash_ema'] = mid if ema is None else 0.1 * mid + 0.9 * ema
        limit = LIMITS['ASH_COATED_OSMIUM']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        for ask_px in sorted(od.sell_orders):
            if ask_px >= ASH_FAIR or buy_cap <= 0:
                break
            qty = -od.sell_orders[ask_px]
            take = min(qty, ASH_AGG_MAX, buy_cap)
            if take > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ask_px, take))
                pos += take
                buy_cap -= take
        for bid_px in sorted(od.buy_orders, reverse=True):
            if bid_px <= ASH_FAIR or sell_cap <= 0:
                break
            qty = od.buy_orders[bid_px]
            take = min(qty, ASH_AGG_MAX, sell_cap)
            if take > 0:
                orders.append(Order('ASH_COATED_OSMIUM', bid_px, -take))
                pos -= take
                sell_cap -= take
        if pos > ASH_UNWIND_THRESH and sell_cap > 0:
            unwind = min(ASH_UNWIND_CHUNK, pos - ASH_UNWIND_THRESH, sell_cap)
            unwind_px = ASH_FAIR + 1
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', unwind_px, -unwind))
                pos -= unwind
                sell_cap -= unwind
        if pos < -ASH_UNWIND_THRESH and buy_cap > 0:
            unwind = min(ASH_UNWIND_CHUNK, -ASH_UNWIND_THRESH - pos, buy_cap)
            unwind_px = ASH_FAIR - 1
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', unwind_px, unwind))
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
        bb, ba, mid = self._best(od)
        if bb is None:
            return orders
        last_ts = data.get('p_last_ts')
        if last_ts is not None and ts < last_ts:
            pass
        data['p_last_ts'] = ts
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, limit - pos)
        if buy_cap <= 0:
            return orders
        remaining = buy_cap
        for ask_px in sorted(od.sell_orders):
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
            if product == 'ASH_COATED_OSMIUM':
                orders = self._ash(od, pos, data)
                if orders:
                    result[product] = orders
            elif product == 'INTARIAN_PEPPER_ROOT':
                orders = self._pepper(od, pos, data, state.timestamp)
                if orders:
                    result[product] = orders
        return (result, 0, json.dumps(data))