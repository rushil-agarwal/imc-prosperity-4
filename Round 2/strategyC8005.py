from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
FAIR = 10000

def best(od):
    if not od.buy_orders or not od.sell_orders:
        return (None, None)
    bb = max(od.buy_orders)
    ba = min(od.sell_orders)
    return (int(bb), int(ba)) if bb > 0 and ba > 0 else (None, None)

class Trader:

    def bid(self):
        return 500

    def _load(self, raw):
        d = {'prev_mid': None, 'ema': None}
        if not raw:
            return d
        try:
            s = json.loads(raw)
            [s.setdefault(k, v) for k, v in d.items()]
            return s
        except:
            return d

    def _ash(self, od, pos, data):
        orders = []
        bb, ba = best(od)
        if bb is None:
            return orders
        mid = (bb + ba) / 2.0
        prev_mid = data['prev_mid']
        ema = data['ema']
        data['ema'] = mid if ema is None else 0.05 * mid + 0.95 * ema
        data['prev_mid'] = mid
        jump = mid - prev_mid if prev_mid is not None else 0
        lim = LIMITS['ASH_COATED_OSMIUM']
        bc = max(0, lim - pos)
        sc = max(0, lim + pos)
        if ba <= FAIR - 2 and bc > 0:
            t = min(-od.sell_orders[ba], 25, bc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ba, t))
                bc -= t
                pos += t
        if bb >= FAIR + 2 and sc > 0:
            t = min(od.buy_orders[bb], 25, sc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', bb, -t))
                sc -= t
                pos -= t
        if pos > 35 and sc > 0:
            u = min(15, pos - 35, sc)
            orders.append(Order('ASH_COATED_OSMIUM', FAIR + 1, -u))
            sc -= u
        if pos < -35 and bc > 0:
            u = min(15, -35 - pos, bc)
            orders.append(Order('ASH_COATED_OSMIUM', FAIR - 1, u))
            bc -= u
        if jump >= 7 and bc > 0:
            ride_px = bb - 1
            t = min(15, bc)
            if t > 0 and ride_px > FAIR - 5:
                orders.append(Order('ASH_COATED_OSMIUM', ride_px, t))
                bc -= t
        elif jump <= -7 and sc > 0:
            ride_px = ba + 1
            t = min(15, sc)
            if t > 0 and ride_px < FAIR + 5:
                orders.append(Order('ASH_COATED_OSMIUM', ride_px, -t))
                sc -= t
        if bc > 0 and bb < FAIR:
            t = min(12, bc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', min(bb + 1, FAIR - 1), t))
                bc -= t
        if sc > 0 and ba > FAIR:
            t = min(12, sc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', max(ba - 1, FAIR + 1), -t))
                sc -= t
        if bc > 0 and bb < FAIR - 6:
            orders.append(Order('ASH_COATED_OSMIUM', FAIR - 8, min(15, bc)))
        if sc > 0 and ba > FAIR + 6:
            orders.append(Order('ASH_COATED_OSMIUM', FAIR + 8, -min(15, sc)))
        return orders

    def _pepper(self, od, pos, data, ts):
        orders = []
        bb, ba = best(od)
        if ba is None:
            return orders
        rem = max(0, LIMITS['INTARIAN_PEPPER_ROOT'] - pos)
        if rem <= 0:
            return orders
        for apx in sorted(od.sell_orders):
            if rem <= 0:
                break
            t = min(-od.sell_orders[apx], rem)
            if t > 0:
                orders.append(Order('INTARIAN_PEPPER_ROOT', int(apx), t))
                rem -= t
        if rem > 0:
            orders.append(Order('INTARIAN_PEPPER_ROOT', int(ba), rem))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result = {}
        for product, od in state.order_depths.items():
            pos = state.position.get(product, 0)
            if product == 'ASH_COATED_OSMIUM':
                o = self._ash(od, pos, data)
            elif product == 'INTARIAN_PEPPER_ROOT':
                o = self._pepper(od, pos, data, state.timestamp)
            else:
                continue
            if o:
                result[product] = o
        return (result, 0, json.dumps(data))