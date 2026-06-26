from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR_BASE = 10000
ASH_MM_SIZE_BASE = 20
ASH_UNWIND = 30
PEPPER_MAX_LONG = 80
PEPPER_ENTRY_EDGE_BASE = 20
PEPPER_BREAKDOWN_BASE = 18
PEPPER_AGG_SIZE = 25
PEPPER_MM_SIZE = 15
ASH_HIST_LEN = 80
PEPPER_HIST_LEN = 140

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def avg(xs):
    return sum(xs) / len(xs) if xs else 0.0

def last_n(xs, n):
    if n <= 0:
        return []
    return xs[-n:]

class Trader:

    def bid(self):
        return 15

    def _append_bounded(self, lst, value, maxlen):
        lst.append(value)
        if len(lst) > maxlen:
            del lst[:len(lst) - maxlen]

    def _ema(self, prev, value, alpha):
        if prev is None:
            return value
        return alpha * value + (1.0 - alpha) * prev

    def _load(self, traderData: str):
        base = {'ash_mid_hist': [], 'ash_fair': ASH_FAIR_BASE, 'ash_spread_ema': None, 'ash_vol_ema': None, 'pepper_hist': [], 'pepper_anchor': None, 'pepper_fast_ema': None, 'pepper_slow_ema': None, 'pepper_vol_ema': None, 'pepper_spread_ema': None, 'pepper_peak': None, 'pepper_ticks': 0, 'pepper_prev_trend': None, 'pepper_prev_mid': None, 'pepper_regime': 'boot', 'last_ts': None}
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

    def _update_ash_state(self, data: dict, mid: float, spread: float):
        hist = data['ash_mid_hist']
        self._append_bounded(hist, mid, ASH_HIST_LEN)
        prev_fair = data.get('ash_fair', ASH_FAIR_BASE)
        recent = last_n(hist, 10)
        medium = last_n(hist, 30)
        long = last_n(hist, 60)
        recent_mean = avg(recent) if recent else mid
        medium_mean = avg(medium) if medium else mid
        long_mean = avg(long) if long else mid
        diffs = [abs(hist[i] - hist[i - 1]) for i in range(1, len(hist))]
        vol = avg(last_n(diffs, 12)) if diffs else 0.0
        anchor = 0.55 * long_mean + 0.45 * recent_mean
        if len(hist) < 12:
            alpha = 0.02
        else:
            deviation = abs(anchor - prev_fair)
            alpha = 0.03
            if deviation > max(4.0, 2.0 * vol):
                alpha = 0.06
            if deviation > max(8.0, 3.5 * vol):
                alpha = 0.1
        new_fair = (1.0 - alpha) * prev_fair + alpha * anchor
        if len(hist) >= 5:
            low = min(recent_mean, medium_mean, long_mean) - 12
            high = max(recent_mean, medium_mean, long_mean) + 12
            new_fair = clamp(new_fair, low, high)
        data['ash_fair'] = new_fair
        data['ash_vol_ema'] = self._ema(data.get('ash_vol_ema'), vol, 0.12)
        data['ash_spread_ema'] = self._ema(data.get('ash_spread_ema'), spread, 0.12)

    def _ash(self, od: OrderDepth, pos: int, data: dict):
        orders = []
        bb, ba, mid = self._best(od)
        if bb is None:
            return (orders, data)
        spread = max(1.0, ba - bb)
        self._update_ash_state(data, mid, spread)
        fair = float(data.get('ash_fair', ASH_FAIR_BASE))
        vol_ema = float(data.get('ash_vol_ema') or 0.0)
        spread_ema = float(data.get('ash_spread_ema') or spread)
        limit = LIMITS['ASH_COATED_OSMIUM']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        edge = max(1, int(round(0.8 * vol_ema + 0.35 * spread_ema + 1)))
        unwind_edge = max(1, int(round(1.3 * vol_ema + 0.5 * spread_ema + 1)))
        confidence = clamp(1.25 / (1.0 + vol_ema / 4.0), 0.35, 1.0)
        mm_size = max(1, int(round(ASH_MM_SIZE_BASE * confidence)))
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
                px = max(1, min(bb, int(round(fair))))
                orders.append(Order('ASH_COATED_OSMIUM', px, -unwind))
                pos -= unwind
                sell_cap -= unwind
        if pos < -40 and buy_cap > 0:
            unwind = min(ASH_UNWIND, -20 - pos, buy_cap)
            if unwind > 0:
                px = max(1, min(ba, int(round(fair))))
                orders.append(Order('ASH_COATED_OSMIUM', px, unwind))
                pos += unwind
                buy_cap -= unwind
        if buy_cap > 0 and bb < fair - 0.5 * edge:
            qty = min(mm_size, buy_cap)
            px = max(1, min(bb + 1, int(round(fair)) - 1))
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, qty))
        if sell_cap > 0 and ba > fair + 0.5 * edge:
            qty = min(mm_size, sell_cap)
            px = max(1, max(ba - 1, int(round(fair)) + 1))
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px, -qty))
        return (orders, data)

    def _pepper(self, od: OrderDepth, pos: int, data: dict, ts: int):
        orders = []
        bb, ba, mid = self._best(od)
        if bb is None:
            return (orders, data)
        spread = max(1.0, ba - bb)
        last_ts = data.get('last_ts')
        if last_ts is not None and ts < last_ts:
            data['pepper_anchor'] = None
            data['pepper_fast_ema'] = None
            data['pepper_slow_ema'] = None
            data['pepper_vol_ema'] = None
            data['pepper_spread_ema'] = None
            data['pepper_peak'] = None
            data['pepper_ticks'] = 0
            data['pepper_prev_trend'] = None
            data['pepper_prev_mid'] = None
            data['pepper_regime'] = 'boot'
        hist = data['pepper_hist']
        self._append_bounded(hist, mid, PEPPER_HIST_LEN)
        prev_mid = data.get('pepper_prev_mid')
        jump = abs(mid - prev_mid) if prev_mid is not None else 0.0
        fast = self._ema(data.get('pepper_fast_ema'), mid, 0.22)
        slow = self._ema(data.get('pepper_slow_ema'), mid, 0.06)
        vol_ema = self._ema(data.get('pepper_vol_ema'), jump, 0.12)
        spread_ema = self._ema(data.get('pepper_spread_ema'), spread, 0.12)
        data['pepper_fast_ema'] = fast
        data['pepper_slow_ema'] = slow
        data['pepper_vol_ema'] = vol_ema
        data['pepper_spread_ema'] = spread_ema
        anchor = data.get('pepper_anchor')
        if anchor is None:
            anchor = mid
        trend = fast - slow
        trend_norm = trend / max(1.0, vol_ema if vol_ema is not None else 1.0)
        prev_trend = data.get('pepper_prev_trend')
        prev_regime = data.get('pepper_regime', 'boot')
        strong_up = trend_norm > 0.55
        choppy = abs(trend_norm) < 0.22 and (vol_ema or 0.0) > 1.5
        weakening = prev_trend is not None and trend_norm * prev_trend < 0 and (abs(trend_norm) < 0.65)
        peak = data.get('pepper_peak')
        if peak is None or weakening or prev_regime == 'boot':
            peak = mid
            anchor = mid
        else:
            peak = max(peak, mid)
        data['pepper_peak'] = peak
        data['pepper_anchor'] = anchor
        breakdown = max(PEPPER_BREAKDOWN_BASE, int(round(1.5 * (vol_ema or 0.0) + 0.6 * (spread_ema or spread) + 1)))
        entry_edge = max(PEPPER_ENTRY_EDGE_BASE // 2, int(round(0.9 * (vol_ema or 0.0) + 0.45 * (spread_ema or spread) + 2)))
        broken = mid <= peak - breakdown and mid < slow - 0.3 * max(1.0, vol_ema or 0.0)
        drift = fast - slow
        anchor_gap = mid - anchor
        confidence = clamp((max(0.0, trend_norm) + max(0.0, anchor_gap / max(1.0, vol_ema or 1.0))) / 3.0, 0.0, 1.0)
        if choppy or broken or (not strong_up):
            confidence *= 0.35 if choppy else 0.15 if broken else 0.55
        if weakening:
            confidence *= 0.25
        target = int(round(LIMITS['INTARIAN_PEPPER_ROOT'] * confidence))
        target = clamp(target, 0, PEPPER_MAX_LONG)
        ticks = int(data.get('pepper_ticks', 0)) + 1
        if ticks <= 20:
            target = max(target, 25)
        elif ticks <= 80 and strong_up and (not choppy):
            target = max(target, 35)
        prev_target_proxy = int(round(clamp(pos if pos is not None else 0, 0, PEPPER_MAX_LONG)))
        target = min(target, prev_target_proxy + 18) if strong_up else target
        if broken or choppy:
            target = min(target, max(0, int(round(0.15 * LIMITS['INTARIAN_PEPPER_ROOT']))))
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        if (broken or weakening or choppy) and pos > 0 and (sell_cap > 0):
            cut = min(pos, max(15, PEPPER_MM_SIZE), sell_cap)
            if cut > 0:
                px = max(1, bb)
                orders.append(Order('INTARIAN_PEPPER_ROOT', px, -cut))
                pos -= cut
                sell_cap -= cut
        if pos > target and sell_cap > 0:
            cut = min(pos - target, max(10, PEPPER_MM_SIZE), sell_cap)
            if cut > 0:
                px = max(1, bb)
                orders.append(Order('INTARIAN_PEPPER_ROOT', px, -cut))
                pos -= cut
                sell_cap -= cut
        fair = slow + 0.35 * drift
        if fair <= 0:
            fair = mid
        if pos < target and buy_cap > 0 and (not broken):
            need = min(target - pos, buy_cap)
            for ask, qty in sorted(od.sell_orders.items()):
                if need <= 0 or buy_cap <= 0:
                    break
                if ask <= fair + entry_edge:
                    take = min(-qty, need, buy_cap)
                    if take > 0:
                        orders.append(Order('INTARIAN_PEPPER_ROOT', ask, take))
                        pos += take
                        buy_cap -= take
                        need -= take
            if need > 0 and buy_cap > 0 and strong_up and (not choppy):
                take = min(PEPPER_AGG_SIZE, need, buy_cap)
                if take > 0:
                    px = max(1, min(ba, int(round(fair + 0.5))))
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, take))
                    pos += take
                    buy_cap -= take
                    need -= take
            if need > 0 and buy_cap > 0 and strong_up and (not weakening):
                take = min(PEPPER_MM_SIZE, need, buy_cap)
                if take > 0:
                    px = max(1, min(bb + 1, int(round(fair)) - 1))
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, take))
                    pos += take
                    buy_cap -= take
        if pos > target and sell_cap > 0:
            cut = min(pos - target, max(10, PEPPER_MM_SIZE), sell_cap)
            if cut > 0:
                px = max(1, bb)
                orders.append(Order('INTARIAN_PEPPER_ROOT', px, -cut))
                pos -= cut
                sell_cap -= cut
        data['pepper_prev_trend'] = trend_norm
        data['pepper_prev_mid'] = mid
        data['pepper_ticks'] = ticks
        data['pepper_regime'] = 'up' if strong_up else 'choppy' if choppy else 'weak'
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