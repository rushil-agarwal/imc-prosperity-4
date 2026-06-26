from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200}
HP_FAIR = 10000
HP_SKEW_PER = 30
HP_AGG_THRESH = 40
HP_PASSIVE_QTY = 10
HP_AGG_QTY = 10
VE_EMA_ALPHA = 2.0 / (200 + 1)
VE_SKEW_PER = 50
VE_PASSIVE_QTY = 20
VE_MAX_SKEW = 4

def _best_bid(od: OrderDepth):
    return max(od.buy_orders) if od.buy_orders else None

def _best_ask(od: OrderDepth):
    return min(od.sell_orders) if od.sell_orders else None

class Trader:

    def _load(self, raw: str) -> dict:
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _hydrogel(self, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        bb = _best_bid(od)
        ba = _best_ask(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        limit = LIMITS['HYDROGEL_PACK']
        buy_cap = limit - pos
        sell_cap = limit + pos
        inv_skew = -int(pos / HP_SKEW_PER)
        our_bid = int(bb + 1 + inv_skew)
        our_ask = int(ba - 1 + inv_skew)
        our_bid = min(our_bid, HP_FAIR - 1)
        our_ask = max(our_ask, HP_FAIR + 1)
        if our_bid < our_ask:
            if buy_cap > 0:
                orders.append(Order('HYDROGEL_PACK', our_bid, min(HP_PASSIVE_QTY, buy_cap)))
            if sell_cap > 0:
                orders.append(Order('HYDROGEL_PACK', our_ask, -min(HP_PASSIVE_QTY, sell_cap)))
        if mid < HP_FAIR - HP_AGG_THRESH and buy_cap > HP_PASSIVE_QTY:
            remaining = buy_cap - HP_PASSIVE_QTY
            orders.append(Order('HYDROGEL_PACK', ba, min(HP_AGG_QTY, remaining)))
        elif mid > HP_FAIR + HP_AGG_THRESH and sell_cap > HP_PASSIVE_QTY:
            remaining = sell_cap - HP_PASSIVE_QTY
            orders.append(Order('HYDROGEL_PACK', bb, -min(HP_AGG_QTY, remaining)))
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _best_bid(od)
        ba = _best_ask(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        ema = data.get('ve_ema', mid)
        ema = VE_EMA_ALPHA * mid + (1.0 - VE_EMA_ALPHA) * ema
        data['ve_ema'] = ema
        limit = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = limit - pos
        sell_cap = limit + pos
        inv_skew = int(max(-VE_MAX_SKEW, min(VE_MAX_SKEW, -pos / VE_SKEW_PER)))
        our_bid = int(bb + 1 + inv_skew)
        our_ask = int(ba - 1 + inv_skew)
        our_bid = min(our_bid, int(ema))
        our_ask = max(our_ask, int(ema) + 1)
        if our_bid >= ba or our_ask <= bb:
            return orders
        if buy_cap > 0 and our_bid > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_bid, min(VE_PASSIVE_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_ask, -min(VE_PASSIVE_QTY, sell_cap)))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        for product, od in state.order_depths.items():
            if product not in LIMITS:
                continue
            pos = state.position.get(product, 0)
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, pos)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, pos, data)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))