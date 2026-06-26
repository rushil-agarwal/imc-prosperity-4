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
        d = {'ema': None}
        if not raw:
            return d
        try:
            s = json.loads(raw)
            s.setdefault('ema', None)
            return s
        except:
            return d

    def _ash(self, od, pos, data):
        orders = []
        bb, ba = best(od)
        if bb is None:
            return orders
        ema = data['ema']
        mid = (bb + ba) / 2.0
        data['ema'] = mid if ema is None else 0.05 * mid + 0.95 * ema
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
        if bc > 0 and bb < FAIR:
            px1 = min(bb + 1, FAIR - 1)
            t = min(10, bc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px1, t))
                bc -= t
        if sc > 0 and ba > FAIR:
            px1 = max(ba - 1, FAIR + 1)
            t = min(10, sc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', px1, -t))
                sc -= t
        L2 = 8
        if bc > 0 and bb < FAIR - (L2 - 2):
            t = min(20, bc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', FAIR - L2, t))
        if sc > 0 and ba > FAIR + (L2 - 2):
            t = min(20, sc)
            if t > 0:
                orders.append(Order('ASH_COATED_OSMIUM', FAIR + L2, -t))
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