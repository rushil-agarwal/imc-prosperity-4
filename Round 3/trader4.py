from datamodel import Order, OrderDepth, TradingState
import json
import math
LIMITS = {'VELVETFRUIT_EXTRACT': 200, 'VEV_4000': 300, 'VEV_4500': 300, 'VEV_5000': 300, 'VEV_5100': 300, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300, 'VEV_6000': 300, 'VEV_6500': 300}
LIQUID_STRIKES = [5000, 5100, 5200, 5300, 5400, 5500]

def best(od: OrderDepth):
    if not od.buy_orders or not od.sell_orders:
        return (None, None, None, None)
    bb = max(od.buy_orders)
    ba = min(od.sell_orders)
    if bb <= 0 or ba <= 0:
        return (None, None, None, None)
    bv = od.buy_orders[bb]
    av = -od.sell_orders[ba]
    return (bb, ba, bv, av)

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

class Trader:

    def _load(self, raw):
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _save(self, data):
        try:
            return json.dumps(data)
        except Exception:
            return '{}'

    def _ema(self, data, key, value, alpha):
        prev = data.get(key, value)
        new = (1.0 - alpha) * prev + alpha * value
        data[key] = new
        return new

    def _choose_pair(self, S):
        if len(LIQUID_STRIKES) < 2:
            return (None, None)
        if S <= LIQUID_STRIKES[0]:
            return (LIQUID_STRIKES[0], LIQUID_STRIKES[1])
        if S >= LIQUID_STRIKES[-1]:
            return (LIQUID_STRIKES[-2], LIQUID_STRIKES[-1])
        for i in range(len(LIQUID_STRIKES) - 1):
            k1 = LIQUID_STRIKES[i]
            k2 = LIQUID_STRIKES[i + 1]
            if k1 <= S <= k2:
                return (k1, k2)
        return (LIQUID_STRIKES[0], LIQUID_STRIKES[1])

    def _trade_ve(self, state, data):
        orders = {}
        od = state.order_depths.get('VELVETFRUIT_EXTRACT')
        if od is None:
            return (orders, 0.0)
        pack = best(od)
        if pack[0] is None:
            return (orders, 0.0)
        bb, ba, bv, av = pack
        S = (bb + ba) / 2.0
        den = bv + av
        if den > 0:
            imbalance = (bv - av) / den
        else:
            imbalance = 0.0
        fast = self._ema(data, 've_fast', S, 0.25)
        slow = self._ema(data, 've_slow', S, 0.08)
        prev_S = data.get('prev_S', S)
        dS = S - prev_S
        data['prev_S'] = S
        signal = 0.85 * (fast - slow) + 4.0 * imbalance + 0.35 * dS
        limit = LIMITS['VELVETFRUIT_EXTRACT']
        pos = state.position.get('VELVETFRUIT_EXTRACT', 0)
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        spread = max(1.0, ba - bb)
        take_edge = max(1.2, 0.25 * spread)
        fair = 0.7 * fast + 0.3 * slow
        if ba <= fair - take_edge and buy_cap > 0:
            q = min(buy_cap, max(1, int(12 + abs(fair - ba) * 4)))
            orders.setdefault('VELVETFRUIT_EXTRACT', []).append(Order('VELVETFRUIT_EXTRACT', int(ba), q))
        if bb >= fair + take_edge and sell_cap > 0:
            q = min(sell_cap, max(1, int(12 + abs(bb - fair) * 4)))
            orders.setdefault('VELVETFRUIT_EXTRACT', []).append(Order('VELVETFRUIT_EXTRACT', int(bb), -q))
        return (orders, signal)

    def _trade_spread(self, state, data, signal):
        orders = {}
        ve_od = state.order_depths.get('VELVETFRUIT_EXTRACT')
        if ve_od is None:
            return orders
        ve_pack = best(ve_od)
        if ve_pack[0] is None:
            return orders
        S = (ve_pack[0] + ve_pack[1]) / 2.0
        low, high = self._choose_pair(S)
        if low is None or high is None:
            return orders
        low_p = f'VEV_{low}'
        high_p = f'VEV_{high}'
        low_od = state.order_depths.get(low_p)
        high_od = state.order_depths.get(high_p)
        if low_od is None or high_od is None:
            return orders
        low_pack = best(low_od)
        high_pack = best(high_od)
        if low_pack[0] is None or high_pack[0] is None:
            return orders
        lb, la, lbv, lav = low_pack
        hb, ha, hbv, hav = high_pack
        low_pos = state.position.get(low_p, 0)
        high_pos = state.position.get(high_p, 0)
        active_low = data.get('active_low')
        active_high = data.get('active_high')
        active_dir = data.get('active_dir', 0)
        age = data.get('age', 0)
        bullish = signal > 1.35
        bearish = signal < -1.35
        neutral = abs(signal) < 0.65
        if active_dir != 0 and active_low is not None and (active_high is not None):
            if active_low == low and active_high == high:
                age += 1
                data['age'] = age
                if active_dir == 1 and (bearish or neutral or age >= 10) or (active_dir == -1 and (bullish or neutral or age >= 10)):
                    if active_dir == 1:
                        if low_pos > 0:
                            q = min(low_pos, lbv)
                            if q > 0:
                                orders.setdefault(low_p, []).append(Order(low_p, int(lb), -q))
                        if high_pos < 0:
                            q = min(-high_pos, hav)
                            if q > 0:
                                orders.setdefault(high_p, []).append(Order(high_p, int(ha), q))
                    if active_dir == -1:
                        if low_pos < 0:
                            q = min(-low_pos, lav)
                            if q > 0:
                                orders.setdefault(low_p, []).append(Order(low_p, int(la), q))
                        if high_pos > 0:
                            q = min(high_pos, hbv)
                            if q > 0:
                                orders.setdefault(high_p, []).append(Order(high_p, int(hb), -q))
                    if abs(low_pos) == 0 and abs(high_pos) == 0:
                        data['active_dir'] = 0
                        data['active_low'] = None
                        data['active_high'] = None
                        data['age'] = 0
                    return orders
        if active_dir == 0:
            size = int(clamp(20 + abs(signal) * 12, 10, 90))
            if bullish:
                buy_cap_low = max(0, LIMITS[low_p] - low_pos)
                sell_cap_high = max(0, LIMITS[high_p] + high_pos)
                q = min(size, lav, hbv, buy_cap_low, sell_cap_high)
                if q > 0:
                    orders.setdefault(low_p, []).append(Order(low_p, int(la), q))
                    orders.setdefault(high_p, []).append(Order(high_p, int(hb), -q))
                    data['active_dir'] = 1
                    data['active_low'] = low
                    data['active_high'] = high
                    data['age'] = 0
                    return orders
            if bearish:
                sell_cap_low = max(0, LIMITS[low_p] + low_pos)
                buy_cap_high = max(0, LIMITS[high_p] - high_pos)
                q = min(size, lbv, hav, sell_cap_low, buy_cap_high)
                if q > 0:
                    orders.setdefault(low_p, []).append(Order(low_p, int(lb), -q))
                    orders.setdefault(high_p, []).append(Order(high_p, int(ha), q))
                    data['active_dir'] = -1
                    data['active_low'] = low
                    data['active_high'] = high
                    data['age'] = 0
                    return orders
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result = {}
        ve_orders, signal = self._trade_ve(state, data)
        for p, os in ve_orders.items():
            if os:
                result.setdefault(p, []).extend(os)
        spread_orders = self._trade_spread(state, data, signal)
        for p, os in spread_orders.items():
            if os:
                result.setdefault(p, []).extend(os)
        return (result, 0, self._save(data))