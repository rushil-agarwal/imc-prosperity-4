from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200}
HP_EMA_ALPHA = 2.0 / (100 + 1)
HP_SKEW_PER = 20
HP_MAX_SKEW = 5
HP_PASSIVE_QTY = 75
HP_ONE_SIDE_THRESH = 150
VE_EMA_ALPHA = 2.0 / (200 + 1)
VE_SKEW_PER = 40
VE_MAX_SKEW = 4
VE_PASSIVE_QTY = 125
VE_ONE_SIDE_THRESH = 150

def _bb(od: OrderDepth):
    return max(od.buy_orders) if od.buy_orders else None

def _ba(od: OrderDepth):
    return min(od.sell_orders) if od.sell_orders else None

class Trader:

    def _load(self, raw: str) -> dict:
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _hydrogel(self, od: OrderDepth, pos: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        ema = data.get('hp_ema', mid)
        ema = HP_EMA_ALPHA * mid + (1.0 - HP_EMA_ALPHA) * ema
        data['hp_ema'] = ema
        limit = LIMITS['HYDROGEL_PACK']
        buy_cap = limit - pos
        sell_cap = limit + pos
        raw_skew = -pos / HP_SKEW_PER
        inv_skew = int(max(-HP_MAX_SKEW, min(HP_MAX_SKEW, raw_skew)))
        our_bid = min(int(bb + 1 + inv_skew), int(ema))
        our_ask = max(int(ba - 1 + inv_skew), int(ema) + 1)
        if our_bid >= our_ask:
            return orders
        if pos < HP_ONE_SIDE_THRESH and buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_bid, min(HP_PASSIVE_QTY, buy_cap)))
        if pos > -HP_ONE_SIDE_THRESH and sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_ask, -min(HP_PASSIVE_QTY, sell_cap)))
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        ema = data.get('ve_ema', mid)
        ema = VE_EMA_ALPHA * mid + (1.0 - VE_EMA_ALPHA) * ema
        data['ve_ema'] = ema
        limit = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = limit - pos
        sell_cap = limit + pos
        raw_skew = -pos / VE_SKEW_PER
        inv_skew = int(max(-VE_MAX_SKEW, min(VE_MAX_SKEW, raw_skew)))
        our_bid = min(int(bb + 1 + inv_skew), int(ema))
        our_ask = max(int(ba - 1 + inv_skew), int(ema) + 1)
        if our_bid >= ba or our_ask <= bb or our_bid >= our_ask:
            return orders
        if pos < VE_ONE_SIDE_THRESH and buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_bid, min(VE_PASSIVE_QTY, buy_cap)))
        if pos > -VE_ONE_SIDE_THRESH and sell_cap > 0:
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
                orders = self._hydrogel(od, pos, data)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, pos, data)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))