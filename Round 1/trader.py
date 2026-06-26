from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
import math
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR = 10000
ASH_MM_SIZE = 20
ASH_UNWIND = 30
PEPPER_LIMIT = 80
PEPPER_ENTRY_EDGE = 20
PEPPER_MM_SIZE = 15
PEPPER_AGG_SIZE = 25
PEPPER_SLOPE_BULL = 0.04
PEPPER_SLOPE_BEAR = -0.04
PEPPER_TREND_TARGET = 70
PEPPER_NEUTRAL_TARGET = 0
PEPPER_BD_MULT = 2.5
PEPPER_BD_FLOOR = 12
FAST_ALPHA = 0.2
SLOW_ALPHA = 0.05
VOL_ALPHA = 0.1
SLOPE_WINDOW = 50

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

class Trader:

    def _load(self, traderData: str) -> dict:
        base = {'ash_mid_hist': [], 'pepper_fast_ema': None, 'pepper_slow_ema': None, 'pepper_rolling_std': None, 'pepper_mid_hist': [], 'pepper_ticks': 0, 'pepper_regime': 'neutral', 'last_ts': None}
        if not traderData:
            return base
        try:
            d = json.loads(traderData)
            for k, v in base.items():
                d.setdefault(k, v)
            return d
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

    def _ash(self, od: OrderDepth, pos: int) -> List[Order]:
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
            data['pepper_fast_ema'] = None
            data['pepper_slow_ema'] = None
            data['pepper_rolling_std'] = None
            data['pepper_mid_hist'] = []
            data['pepper_ticks'] = 0
            data['pepper_regime'] = 'neutral'
        fast = data['pepper_fast_ema']
        slow = data['pepper_slow_ema']
        rstd = data['pepper_rolling_std']
        if fast is None:
            fast = mid
        else:
            prev_fast = fast
            fast = FAST_ALPHA * mid + (1 - FAST_ALPHA) * fast
            ret = mid - prev_fast
            var = ret * ret
            rstd = rstd or var
            rstd = VOL_ALPHA * var + (1 - VOL_ALPHA) * rstd
        if slow is None:
            slow = mid
        else:
            slow = SLOW_ALPHA * mid + (1 - SLOW_ALPHA) * slow
        rolling_std = math.sqrt(rstd) if rstd else 1.0
        hist = data['pepper_mid_hist']
        hist.append(mid)
        if len(hist) > SLOPE_WINDOW:
            hist = hist[-SLOPE_WINDOW:]
        n = len(hist)
        if n >= 10:
            mean_y = sum(hist) / n
            sx2 = sy = 0.0
            for i, y in enumerate(hist):
                sx2 += (i - n / 2) ** 2
                sy += (i - n / 2) * (y - mean_y)
            slope = sy / sx2 if sx2 > 0 else 0.0
        else:
            slope = 0.0
        ema_gap = fast - slow
        if ema_gap > rolling_std * 0.5 and slope > PEPPER_SLOPE_BULL:
            regime = 'bull'
        elif ema_gap < -rolling_std * 0.5 and slope < PEPPER_SLOPE_BEAR:
            regime = 'bear'
        else:
            regime = 'neutral'
        ticks = int(data.get('pepper_ticks', 0)) + 1
        if ticks < 30:
            regime = 'neutral'
        if regime == 'bull':
            strength = clamp(slope / (PEPPER_SLOPE_BULL * 2), 0.5, 1.0)
            target = int(round(PEPPER_TREND_TARGET * strength))
        elif regime == 'bear':
            strength = clamp(-slope / (PEPPER_SLOPE_BULL * 2), 0.5, 1.0)
            target = -int(round(PEPPER_TREND_TARGET * strength))
        else:
            target = PEPPER_NEUTRAL_TARGET
        target = clamp(target, -PEPPER_LIMIT, PEPPER_LIMIT)
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        bd_thresh = max(PEPPER_BD_FLOOR, PEPPER_BD_MULT * rolling_std)
        if pos > 0 and fast < slow - bd_thresh * 0.5 and (sell_cap > 0):
            cut = min(pos, 40, sell_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', bb, -cut))
                pos -= cut
                sell_cap -= cut
        if pos < 0 and fast > slow + bd_thresh * 0.5 and (buy_cap > 0):
            cut = min(-pos, 40, buy_cap)
            if cut > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', ba, cut))
                pos += cut
                buy_cap -= cut
        fair = fast
        if pos < target and buy_cap > 0:
            need = min(target - pos, buy_cap)
            for ask, qty in sorted(od.sell_orders.items()):
                if need <= 0 or buy_cap <= 0:
                    break
                if ask <= fair + PEPPER_ENTRY_EDGE:
                    take = min(-qty, need, buy_cap, PEPPER_AGG_SIZE)
                    if take > 0:
                        orders.append(Order('INTARIAN_PEPPER_ROOT', ask, take))
                        pos += take
                        buy_cap -= take
                        need -= take
            if need > 0 and buy_cap > 0:
                take = min(PEPPER_MM_SIZE, need, buy_cap)
                px = min(bb + 1, int(round(fair)) - 1)
                px = max(1, px)
                if take > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, take))
        elif pos > target and sell_cap > 0:
            need = min(pos - target, sell_cap)
            for bid, qty in sorted(od.buy_orders.items(), reverse=True):
                if need <= 0 or sell_cap <= 0:
                    break
                if bid >= fair - PEPPER_ENTRY_EDGE:
                    take = min(qty, need, sell_cap, PEPPER_AGG_SIZE)
                    if take > 0:
                        orders.append(Order('INTARIAN_PEPPER_ROOT', bid, -take))
                        pos -= take
                        sell_cap -= take
                        need -= take
            if need > 0 and sell_cap > 0:
                take = min(PEPPER_MM_SIZE, need, sell_cap)
                px = max(ba - 1, int(round(fair)) + 1)
                if take > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, -take))
        if regime == 'neutral':
            spread = max(1, int(round(rolling_std)))
            if buy_cap > 0 and bb < int(round(fair)):
                qty = min(PEPPER_MM_SIZE, buy_cap)
                px = min(bb + 1, int(round(fair)) - spread)
                px = max(1, px)
                if qty > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, qty))
            if sell_cap > 0 and ba > int(round(fair)):
                qty = min(PEPPER_MM_SIZE, sell_cap)
                px = max(ba - 1, int(round(fair)) + spread)
                if qty > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', px, -qty))
        data['pepper_fast_ema'] = fast
        data['pepper_slow_ema'] = slow
        data['pepper_rolling_std'] = rstd
        data['pepper_mid_hist'] = hist
        data['pepper_ticks'] = ticks
        data['pepper_regime'] = regime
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