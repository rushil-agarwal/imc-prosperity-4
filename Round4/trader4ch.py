from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
from statistics import median
LIMIT = 200
LOOKBACK = 80
GAMMA = 0.1
EDGE = 2.0
SIZE = 30

class Trader:

    def _bb(self, od):
        return max(od.buy_orders) if od.buy_orders else None

    def _ba(self, od):
        return min(od.sell_orders) if od.sell_orders else None

    def run(self, state: TradingState):
        result = {}
        data = {}
        if state.traderData:
            try:
                data = json.loads(state.traderData)
            except:
                data = {}
        od = state.order_depths.get('HYDROGEL_PACK')
        if not od or not od.buy_orders or (not od.sell_orders):
            return (result, 0, json.dumps(data))
        bb = self._bb(od)
        ba = self._ba(od)
        mid = (bb + ba) / 2
        spread = ba - bb
        mids = data.get('mids', [])
        mids.append(mid)
        if len(mids) > 200:
            mids = mids[-200:]
        data['mids'] = mids
        if len(mids) < 10:
            return (result, 0, json.dumps(data))
        fair = median(mids[-LOOKBACK:]) if len(mids) >= LOOKBACK else median(mids)
        pos = state.position.get('HYDROGEL_PACK', 0)
        r = fair - GAMMA * pos
        bid = int(r - spread / 2 - EDGE)
        ask = int(r + spread / 2 + EDGE)
        buy_cap = LIMIT - pos
        sell_cap = LIMIT + pos
        orders: List[Order] = []
        if buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', bid, min(SIZE, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', ask, -min(SIZE, sell_cap)))
        result['HYDROGEL_PACK'] = orders
        return (result, 0, json.dumps(data))