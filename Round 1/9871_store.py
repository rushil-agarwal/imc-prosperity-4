from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR = 10000
ASH_MM_SIZE = 20
ASH_UNWIND = 30
PEPPER_MAX_LONG = 80
PEPPER_ENTRY_EDGE = 20
PEPPER_BREAKDOWN = 18
PEPPER_AGG_SIZE = 25
PEPPER_MM_SIZE = 15

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

class Trader:

    def bid(self):
        return 15

    def _load(self, traderData: str):
        base = {'ash_mid_hist': [], 'pepper_open': None, 'pepper_ema': None, 'pepper_peak': None, 'pepper_ticks': 0, 'last_ts': None}
        if not traderData:
            return base
        try:
            data = json.loads(traderData)
            for k, v in base.items():
                data.setdefault(k, v)
            return data
        except Exception:
            return base

    def _best(self, od: OrderDepth):
        if not od.buy_orders or not od.sell_orders:
            return (None, None, None)
        bb = max(od.buy_orders)
        ba = min(od.sell_orders)
        if bb <= 0 or ba <= 0:
            return (None, None, None)
        return (bb, ba, (bb + ba) / 2.0)

    def _ash(self, od: OrderDepth, pos: int):
        orders = []
        bb, ba, mid = self._best(od)
        if bb is None:
            return orders
        limit = LIMITS['ASH_COATED_OSMIUM']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        for ask, qty in sorted(od.sell_orders.items()):
            if ask <= ASH_FAIR - 1 and buy_cap > 0:
                take = min(-qty, buy_cap)
                if take > 0:
                    orders.append(Order('ASH_COATED_OSMIUM', ask, take))
                    pos += take
                    buy_cap -= take
        for bid, qty in sorted(od.buy_orders.items(), reverse=True):
            if bid >= ASH_FAIR + 1 and sell_cap > 0:
                take = min(qty, sell_cap)
                if take > 0:
                    orders.append(Order('ASH_COATED_OSMIUM', bid, -take))
                    pos -= take
                    sell_cap -= take
        if pos > 40 and sell_cap > 0:
            unwind = min(ASH_UNWIND, pos - 20, sell_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', bb, -unwind))
                pos -= unwind
                sell_cap -= unwind
        if pos < -40 and buy_cap > 0:
            unwind = min(ASH_UNWIND, -20 - pos, buy_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ba, unwind))
                pos += unwind
                buy_cap -= unwind
        if buy_cap > 0 and bb < ASH_FAIR:
            qty = min(ASH_MM_SIZE, buy_cap)
            px = min(bb + 1, ASH_FAIR - 1)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, qty))
        if sell_cap > 0 and ba > ASH_FAIR:
            qty = min(ASH_MM_SIZE, sell_cap)
            px = max(ba - 1, ASH_FAIR + 1)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, -qty))
        return orders

    def _pepper(self, od: OrderDepth, pos: int, data: dict, ts: int):
        orders = []
        bb, ba, mid = self._best(od)
        if bb is None:
            return (orders, data)
        last_ts = data.get('last_ts')
        if last_ts is not None and ts < last_ts:
            data['pepper_open'] = None
            data['pepper_ema'] = None
            data['pepper_peak'] = None
            data['pepper_ticks'] = 0
        open_mid = data['pepper_open']
        if open_mid is None:
            open_mid = mid
        ema = data['pepper_ema']
        if ema is None:
            ema = mid
        else:
            ema = 0.05 * mid + 0.95 * ema
        peak = data['pepper_peak']
        if peak is None:
            peak = mid
        peak = max(peak, mid)
        ticks = int(data.get('pepper_ticks', 0)) + 1
        slope = (mid - open_mid) / max(1, ticks)
        remaining = max(0, 10000 - ticks)
        forecast_end = mid + max(0.0, slope) * remaining
        edge = forecast_end - mid
        target = int(clamp(edge / 15.0, 0, PEPPER_MAX_LONG))
        if ticks <= 100:
            target = max(target, 50)
        if ticks <= 20:
            target = PEPPER_MAX_LONG
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        broken = mid <= peak - PEPPER_BREAKDOWN and mid < ema - 4
        if broken and pos > 0 and (sell_cap > 0):
            cut = min(pos, 30, sell_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', bb, -cut))
                pos -= cut
                sell_cap -= cut
        if pos < target and buy_cap > 0:
            need = min(target - pos, buy_cap)
            for ask, qty in sorted(od.sell_orders.items()):
                if need <= 0 or buy_cap <= 0:
                    break
                if ask <= forecast_end + PEPPER_ENTRY_EDGE:
                    take = min(-qty, need, buy_cap)
                    if take > 0:
                        orders.append(Order('INTARIAN_PEPPER_ROOT', ask, take))
                        pos += take
                        buy_cap -= take
                        need -= take
            if need > 0 and buy_cap > 0:
                take = min(PEPPER_AGG_SIZE, need, buy_cap)
                if take > 0:
                    px = min(ba, int(round(mid + 1)))
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, take))
                    pos += take
                    buy_cap -= take
            if need > 0 and buy_cap > 0:
                take = min(PEPPER_MM_SIZE, need, buy_cap)
                if take > 0:
                    px = min(bb + 1, int(round(ema)) - 1)
                    px = max(1, px)
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, take))
                    pos += take
                    buy_cap -= take
        data['pepper_open'] = open_mid
        data['pepper_ema'] = ema
        data['pepper_peak'] = peak
        data['pepper_ticks'] = ticks
        data['last_ts'] = ts
        return (orders, data)

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        for product, od in state.order_depths.items():
            pos = state.position.get(product, 0)
            if product == 'ASH_COATED_OSMIUM':
                orders = self._ash(od, pos)
                if orders:
                    result[product] = orders
            elif product == 'INTARIAN_PEPPER_ROOT':
                orders, data = self._pepper(od, pos, data, state.timestamp)
                if orders:
                    result[product] = orders
        return (result, 0, json.dumps(data))