from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR = 10000
ASH_MM_SIZE = 20
ASH_UNWIND = 30
ASH_SOFT_POS = 55
PEPPER_MAX_LONG = 80
PEPPER_ENTRY_EDGE = 8
PEPPER_BREAKDOWN = 18
PEPPER_AGG_SIZE = 25
PEPPER_MM_SIZE = 15
PEPPER_FAST_ALPHA = 0.15
PEPPER_SLOW_ALPHA = 0.04
PEPPER_SLOPE_ALPHA = 0.25
PEPPER_FORECAST_HORIZON = 70

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

class Trader:

    def bid(self):
        return 15

    def _load(self, traderData: str):
        base = {'ash_mid_hist': [], 'pepper_open': None, 'pepper_fast': None, 'pepper_slow': None, 'pepper_slope': 0.0, 'pepper_peak': None, 'pepper_ticks': 0, 'last_ts': None, 'pepper_mid_hist': []}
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
        if pos > ASH_SOFT_POS and sell_cap > 0:
            unwind = min(ASH_UNWIND, pos - 25, sell_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', bb, -unwind))
                pos -= unwind
                sell_cap -= unwind
        if pos < -ASH_SOFT_POS and buy_cap > 0:
            unwind = min(ASH_UNWIND, -25 - pos, buy_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ba, unwind))
                pos += unwind
                buy_cap -= unwind
        inv_skew = int(round(pos / LIMITS['ASH_COATED_OSMIUM'] * 3))
        if buy_cap > 0 and bb < ASH_FAIR:
            qty = min(ASH_MM_SIZE, buy_cap)
            px = min(bb + 1, ASH_FAIR - 1) - inv_skew
            px = min(px, ASH_FAIR - 1)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, qty))
        if sell_cap > 0 and ba > ASH_FAIR:
            qty = min(ASH_MM_SIZE, sell_cap)
            px = max(ba - 1, ASH_FAIR + 1) - inv_skew
            px = max(px, ASH_FAIR + 1)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, -qty))
        if buy_cap > 0 and bb + 2 < ASH_FAIR:
            qty = min(8, buy_cap)
            px = min(bb + 2, ASH_FAIR - 2)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, qty))
        if sell_cap > 0 and ba - 2 > ASH_FAIR:
            qty = min(8, sell_cap)
            px = max(ba - 2, ASH_FAIR + 2)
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
            data['pepper_fast'] = None
            data['pepper_slow'] = None
            data['pepper_slope'] = 0.0
            data['pepper_peak'] = None
            data['pepper_ticks'] = 0
            data['pepper_mid_hist'] = []
        open_mid = data['pepper_open']
        if open_mid is None:
            open_mid = mid
        fast = data.get('pepper_fast')
        if fast is None:
            fast = mid
        else:
            fast = PEPPER_FAST_ALPHA * mid + (1.0 - PEPPER_FAST_ALPHA) * fast
        slow = data.get('pepper_slow')
        if slow is None:
            slow = mid
        else:
            slow = PEPPER_SLOW_ALPHA * mid + (1.0 - PEPPER_SLOW_ALPHA) * slow
        peak = data['pepper_peak']
        if peak is None:
            peak = mid
        peak = max(peak, mid)
        ticks = int(data.get('pepper_ticks', 0)) + 1
        hist = data.get('pepper_mid_hist', [])
        hist.append(mid)
        if len(hist) > 120:
            hist = hist[-120:]
        slope_open = (mid - open_mid) / max(1, ticks)
        if len(hist) >= 20:
            slope_short = (hist[-1] - hist[-20]) / 20.0
        elif len(hist) >= 8:
            slope_short = (hist[-1] - hist[-8]) / 8.0
        else:
            slope_short = slope_open
        slope_raw = 0.65 * slope_short + 0.35 * slope_open
        slope_prev = float(data.get('pepper_slope', 0.0))
        slope = PEPPER_SLOPE_ALPHA * slope_raw + (1.0 - PEPPER_SLOPE_ALPHA) * slope_prev
        momentum = fast - slow
        spread = max(1.0, ba - bb)
        forecast = slow + slope * PEPPER_FORECAST_HORIZON + 0.5 * momentum
        edge = forecast - mid
        target = int(clamp(20 + edge / 6.0 + 3.0 * momentum, 0, PEPPER_MAX_LONG))
        if slope > 0.09:
            target = max(target, 70)
        elif slope > 0.05:
            target = max(target, 45)
        if ticks <= 30 and slope > 0:
            target = max(target, 70)
        if momentum < -2.0 or mid < slow - 10:
            target = min(target, 20)
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        broken = mid <= peak - PEPPER_BREAKDOWN and momentum < -1.5
        if broken:
            target = min(target, 10)
        if pos > target and sell_cap > 0:
            cut = min(pos - target, 35, sell_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', bb, -cut))
                pos -= cut
                sell_cap -= cut
        if broken and pos > 0 and (sell_cap > 0):
            cut = min(pos, 20, sell_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', max(1, bb - 1), -cut))
                pos -= cut
                sell_cap -= cut
        if pos < target and buy_cap > 0:
            need = min(target - pos, buy_cap)
            entry_edge = max(5, int(round(0.35 * spread + PEPPER_ENTRY_EDGE)))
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
                    px = min(bb + 1, int(round(slow)) - 1)
                    px = max(1, px)
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, take))
                    pos += take
                    buy_cap -= take
        if pos > 20 and sell_cap > 0:
            release = min(PEPPER_MM_SIZE, sell_cap, max(0, pos - target // 2))
            if release > 0:
                px = max(ba - 1, int(round(forecast + 6)))
                orders.append(Order('INTARIAN_PEPPER_ROOT', px, -release))
        data['pepper_open'] = open_mid
        data['pepper_fast'] = fast
        data['pepper_slow'] = slow
        data['pepper_slope'] = slope
        data['pepper_peak'] = peak
        data['pepper_ticks'] = ticks
        data['pepper_mid_hist'] = hist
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