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
ASH_FAIR_ALPHA = 0.004
PEPPER_OPEN_ALPHA_FAST = 0.0015
PEPPER_OPEN_ALPHA_SLOW = 0.004
PEPPER_VOL_ALPHA = 0.1
PEPPER_SPREAD_ALPHA = 0.1

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

class Trader:

    def bid(self):
        return 15

    def _ema(self, prev, value, alpha):
        if prev is None:
            return value
        return alpha * value + (1.0 - alpha) * prev

    def _load(self, traderData: str):
        base = {'ash_mid_hist': [], 'ash_fair': ASH_FAIR, 'ash_vol_ema': None, 'pepper_open': None, 'pepper_ema': None, 'pepper_peak': None, 'pepper_vol_ema': None, 'pepper_spread_ema': None, 'pepper_prev_mid': None, 'pepper_ticks': 0, 'last_ts': None}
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

    def _update_ash_fair(self, data: dict, mid: float):
        prev = data.get('ash_fair', ASH_FAIR)
        if prev is None:
            prev = mid
        if abs(mid - prev) > 15:
            alpha = 0.01
        elif abs(mid - prev) > 8:
            alpha = 0.006
        else:
            alpha = ASH_FAIR_ALPHA
        data['ash_fair'] = (1.0 - alpha) * prev + alpha * mid
        hist = data.get('ash_mid_hist', [])
        hist.append(mid)
        if len(hist) > 80:
            del hist[:len(hist) - 80]
        data['ash_mid_hist'] = hist
        diffs = [abs(hist[i] - hist[i - 1]) for i in range(1, len(hist))]
        vol = sum(diffs[-12:]) / max(1, min(12, len(diffs))) if diffs else 0.0
        data['ash_vol_ema'] = self._ema(data.get('ash_vol_ema'), vol, 0.12)

    def _ash(self, od: OrderDepth, pos: int, data: dict):
        orders = []
        bb, ba, mid = self._best(od)
        if bb is None:
            return (orders, data)
        self._update_ash_fair(data, mid)
        fair = float(data.get('ash_fair', ASH_FAIR))
        vol = float(data.get('ash_vol_ema') or 0.0)
        limit = LIMITS['ASH_COATED_OSMIUM']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        edge = max(1, int(round(1.0 + 0.5 * vol)))
        for ask, qty in sorted(od.sell_orders.items()):
            if ask <= fair - edge and buy_cap > 0:
                take = min(-qty, buy_cap)
                if take > 0:
                    orders.append(Order('ASH_COATED_OSMIUM', ask, take))
                    pos += take
                    buy_cap -= take
        for bid, qty in sorted(od.buy_orders.items(), reverse=True):
            if bid >= fair + edge and sell_cap > 0:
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
        if buy_cap > 0 and bb < fair - edge:
            qty = min(ASH_MM_SIZE, buy_cap)
            px = min(bb + 1, int(round(fair)) - 1)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, qty))
        if sell_cap > 0 and ba > fair + edge:
            qty = min(ASH_MM_SIZE, sell_cap)
            px = max(ba - 1, int(round(fair)) + 1)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, -qty))
        return (orders, data)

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
            data['pepper_vol_ema'] = None
            data['pepper_spread_ema'] = None
            data['pepper_prev_mid'] = None
            data['pepper_ticks'] = 0
        open_mid = data['pepper_open']
        if open_mid is None:
            open_mid = mid
        else:
            drift = abs(mid - open_mid)
            alpha = PEPPER_OPEN_ALPHA_FAST if drift > 40 else PEPPER_OPEN_ALPHA_SLOW if drift > 20 else PEPPER_OPEN_ALPHA_SLOW * 0.5
            open_mid = (1.0 - alpha) * open_mid + alpha * mid
        ema = data['pepper_ema']
        if ema is None:
            ema = mid
        else:
            ema = 0.05 * mid + 0.95 * ema
        prev_mid = data.get('pepper_prev_mid')
        jump = abs(mid - prev_mid) if prev_mid is not None else 0.0
        vol_ema = self._ema(data.get('pepper_vol_ema'), jump, PEPPER_VOL_ALPHA)
        spread_ema = self._ema(data.get('pepper_spread_ema'), max(1.0, ba - bb), PEPPER_SPREAD_ALPHA)
        peak = data.get('pepper_peak')
        if peak is None:
            peak = mid
        peak = max(mid, peak * 0.9995)
        ticks = int(data.get('pepper_ticks', 0)) + 1
        slope = (mid - open_mid) / max(1, ticks)
        remaining = max(0, 10000 - ticks)
        forecast_end = mid + max(0.0, slope) * remaining
        edge = forecast_end - mid
        vol_pad = int(round((vol_ema or 0.0) * 0.8 + (spread_ema or 1.0) * 0.5))
        entry_edge = PEPPER_ENTRY_EDGE + max(0, vol_pad // 2)
        breakdown = PEPPER_BREAKDOWN + max(0, vol_pad)
        target = int(clamp(edge / 15.0, 0, PEPPER_MAX_LONG))
        if ticks <= 100:
            target = max(target, 50)
        if ticks <= 20:
            target = PEPPER_MAX_LONG
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        broken = mid <= peak - breakdown and mid < ema - 4
        if mid < open_mid - 1.5 * breakdown:
            target = min(target, 10)
        if broken and pos > 0 and (sell_cap > 0):
            cut = min(pos, 30, sell_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', bb, -cut))
                pos -= cut
                sell_cap -= cut
        if pos > target and sell_cap > 0:
            cut = min(pos - target, 20, sell_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', bb, -cut))
                pos -= cut
                sell_cap -= cut
        if pos < target and buy_cap > 0:
            need = min(target - pos, buy_cap)
            for ask, qty in sorted(od.sell_orders.items()):
                if need <= 0 or buy_cap <= 0:
                    break
                if ask <= forecast_end + entry_edge:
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
                    need -= take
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
        data['pepper_vol_ema'] = vol_ema
        data['pepper_spread_ema'] = spread_ema
        data['pepper_prev_mid'] = mid
        data['pepper_ticks'] = ticks
        data['last_ts'] = ts
        return (orders, data)

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        for product, od in state.order_depths.items():
            pos = state.position.get(product, 0)
            if product == 'ASH_COATED_OSMIUM':
                orders, data = self._ash(od, pos, data)
                if orders:
                    result[product] = orders
            elif product == 'INTARIAN_PEPPER_ROOT':
                orders, data = self._pepper(od, pos, data, state.timestamp)
                if orders:
                    result[product] = orders
        return (result, 0, json.dumps(data))