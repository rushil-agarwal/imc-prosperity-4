from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR = 10000
ASH_MM_SIZE = 20
ASH_UNWIND = 30
PEPPER_MAX_LONG = 80
PEPPER_AGG_SIZE = 25
PEPPER_MM_SIZE = 15
PEPPER_BREAKDOWN = 20
PEPPER_FAST_ALPHA = 0.12
PEPPER_SLOW_ALPHA = 0.04

def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))

def rolling_slope(values: List[float], window: int) -> float:
    n = min(window, len(values))
    if n < 6:
        return 0.0
    ys = values[-n:]
    x_mean = (n - 1) / 2.0
    y_mean = sum(ys) / n
    num = 0.0
    den = 0.0
    for i, y in enumerate(ys):
        dx = i - x_mean
        dy = y - y_mean
        num += dx * dy
        den += dx * dx
    if den <= 0:
        return 0.0
    return num / den

class Trader:

    def _load(self, traderData: str):
        base = {'pepper_open': None, 'pepper_fast': None, 'pepper_slow': None, 'pepper_peak': None, 'pepper_hist': [], 'pepper_ticks': 0, 'last_ts': None}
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
        best_bid = max(od.buy_orders)
        best_ask = min(od.sell_orders)
        if best_bid <= 0 or best_ask <= 0:
            return (None, None, None)
        return (best_bid, best_ask, (best_bid + best_ask) / 2.0)

    def _ash(self, od: OrderDepth, pos: int):
        orders: List[Order] = []
        bb, ba, _ = self._best(od)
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
            px = min(bb + 1, ASH_FAIR - 1)
            qty = min(ASH_MM_SIZE, buy_cap)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, qty))
        if sell_cap > 0 and ba > ASH_FAIR:
            px = max(ba - 1, ASH_FAIR + 1)
            qty = min(ASH_MM_SIZE, sell_cap)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, -qty))
        return orders

    def _pepper(self, od: OrderDepth, pos: int, data: dict, ts: int):
        orders: List[Order] = []
        bb, ba, mid = self._best(od)
        if bb is None:
            return (orders, data)
        last_ts = data.get('last_ts')
        if last_ts is not None and ts < last_ts:
            data['pepper_open'] = None
            data['pepper_fast'] = None
            data['pepper_slow'] = None
            data['pepper_peak'] = None
            data['pepper_hist'] = []
            data['pepper_ticks'] = 0
        open_mid = data.get('pepper_open')
        if open_mid is None:
            open_mid = mid
        fast_prev = data.get('pepper_fast')
        fast = mid if fast_prev is None else PEPPER_FAST_ALPHA * mid + (1.0 - PEPPER_FAST_ALPHA) * fast_prev
        slow_prev = data.get('pepper_slow')
        slow = mid if slow_prev is None else PEPPER_SLOW_ALPHA * mid + (1.0 - PEPPER_SLOW_ALPHA) * slow_prev
        peak = data.get('pepper_peak')
        if peak is None:
            peak = mid
        peak = max(peak, mid)
        hist = list(data.get('pepper_hist', []))
        hist.append(mid)
        if len(hist) > 120:
            hist = hist[-120:]
        ticks = int(data.get('pepper_ticks', 0)) + 1
        s_short = rolling_slope(hist, 15)
        s_long = rolling_slope(hist, 50)
        drift = 0.4 * s_short + 0.6 * s_long
        momentum = fast - slow
        open_bias = mid - open_mid
        spread = max(1.0, ba - bb)
        forecast = slow + 40.0 * drift + 0.5 * momentum
        edge = forecast - mid
        target = int(clamp(38 + edge / 7.5 + 2.5 * momentum, 0, PEPPER_MAX_LONG))
        if ticks <= 25:
            target = max(target, 70)
        if drift > 0.085:
            target = max(target, 75)
        if drift < 0.0 and momentum < 0.0:
            target = min(target, 25)
        broken = mid <= peak - PEPPER_BREAKDOWN and mid < slow - 4
        if broken:
            target = min(target, 5)
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        if pos > target and sell_cap > 0:
            cut = min(pos - target, 35, sell_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', bb, -cut))
                pos -= cut
                sell_cap -= cut
        if broken and pos > 0 and (sell_cap > 0):
            panic = min(pos, 20, sell_cap)
            if panic > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', max(1, bb - 1), -panic))
                pos -= panic
                sell_cap -= panic
        if pos < target and buy_cap > 0:
            need = min(target - pos, buy_cap)
            entry_edge = max(6, int(round(0.35 * spread + 5)))
            for ask, qty in sorted(od.sell_orders.items()):
                if need <= 0 or buy_cap <= 0:
                    break
                if ask <= forecast + entry_edge:
                    take = min(-qty, need, buy_cap)
                    if take > 0:
                        orders.append(Order('INTARIAN_PEPPER_ROOT', ask, take))
                        pos += take
                        buy_cap -= take
                        need -= take
            if need > 0 and buy_cap > 0 and (drift > 0.02 or open_bias > 5):
                take = min(PEPPER_AGG_SIZE, need, buy_cap)
                if take > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', ba, take))
                    pos += take
                    buy_cap -= take
                    need -= take
            if need > 0 and buy_cap > 0:
                take = min(PEPPER_MM_SIZE, need, buy_cap)
                if take > 0:
                    px = min(bb + 1, int(round(slow)) - 1)
                    px = max(1, px)
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, take))
                    pos += take
                    buy_cap -= take
        if pos > 20 and sell_cap > 0 and (momentum < 0.2 or edge < 4):
            release = min(PEPPER_MM_SIZE, sell_cap, pos - 20)
            if release > 0:
                px = max(ba - 1, int(round(forecast + 6)))
                orders.append(Order('INTARIAN_PEPPER_ROOT', px, -release))
        data['pepper_open'] = open_mid
        data['pepper_fast'] = fast
        data['pepper_slow'] = slow
        data['pepper_peak'] = peak
        data['pepper_hist'] = hist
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