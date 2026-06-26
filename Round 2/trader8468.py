from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
FAIR = 10000

def best(od):
    if not od.buy_orders or not od.sell_orders:
        return (None, None, None, None)
    bb = max(od.buy_orders)
    ba = min(od.sell_orders)
    if bb <= 0 or ba <= 0:
        return (None, None, None, None)
    bid_vol = od.buy_orders[bb]
    ask_vol = -od.sell_orders[ba]
    return (bb, ba, bid_vol, ask_vol)

class Trader:

    def bid(self):
        return 500

    def _load(self, raw):
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except:
            return {}

    def _ash(self, od, pos):
        orders = []
        bb, ba, bid_vol, ask_vol = best(od)
        if bb is None:
            return orders
        mid = (bb + ba) / 2
        micro = (bb * ask_vol + ba * bid_vol) / (bid_vol + ask_vol)
        imbalance = (bid_vol - ask_vol) / (bid_vol + ask_vol)
        lim = LIMITS['ASH_COATED_OSMIUM']
        bc = max(0, lim - pos)
        sc = max(0, lim + pos)
        skew = int(imbalance * 2)
        if imbalance > 0.2:
            bid_px = min(bb + 1 + skew, FAIR - 1)
            ask_px = max(ba + 2, FAIR + 1)
        elif imbalance < -0.2:
            bid_px = min(bb - 2, FAIR - 1)
            ask_px = max(ba - 1 + skew, FAIR + 1)
        else:
            bid_px = min(bb + 1, FAIR - 1)
            ask_px = max(ba - 1, FAIR + 1)
        if bc > 0:
            orders.append(Order('ASH_COATED_OSMIUM', int(bid_px), min(20, bc)))
        if sc > 0:
            orders.append(Order('ASH_COATED_OSMIUM', int(ask_px), -min(20, sc)))
        if ba <= FAIR - 2 and bc > 0:
            t = min(-od.sell_orders[ba], 25, bc)
            orders.append(Order('ASH_COATED_OSMIUM', ba, t))
        if bb >= FAIR + 2 and sc > 0:
            t = min(od.buy_orders[bb], 25, sc)
            orders.append(Order('ASH_COATED_OSMIUM', bb, -t))
        return orders

    def _pepper(self, od, pos):
        orders = []
        bb = max(od.buy_orders) if od.buy_orders else None
        ba = min(od.sell_orders) if od.sell_orders else None
        if ba is None:
            return orders
        rem = max(0, LIMITS['INTARIAN_PEPPER_ROOT'] - pos)
        for apx in sorted(od.sell_orders):
            if rem <= 0:
                break
            t = min(-od.sell_orders[apx], rem)
            orders.append(Order('INTARIAN_PEPPER_ROOT', apx, t))
            rem -= t
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result = {}
        for product, od in state.order_depths.items():
            pos = state.position.get(product, 0)
            if product == 'ASH_COATED_OSMIUM':
                orders = self._ash(od, pos)
            elif product == 'INTARIAN_PEPPER_ROOT':
                orders = self._pepper(od, pos)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))