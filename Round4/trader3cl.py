from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
HP_FAIR = 10000
HP_QTY = 50
HP_LIMIT = 200
EOD_TS = 900000
EOD_QTY = 50
VE_QTY = 200
VE_LIMIT = 200
VE_CAP = 50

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

    def _hydrogel(self, od: OrderDepth, pos: int, ts: int) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        buy_cap = HP_LIMIT - pos
        sell_cap = HP_LIMIT + pos
        if ts >= EOD_TS:
            if pos > 0 and sell_cap > 0:
                orders.append(Order('HYDROGEL_PACK', bb, -min(pos, EOD_QTY, sell_cap)))
            elif pos < 0 and buy_cap > 0:
                orders.append(Order('HYDROGEL_PACK', ba, min(-pos, EOD_QTY, buy_cap)))
            return orders
        if bb < HP_FAIR and buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', bb, min(HP_QTY, buy_cap)))
        if ba > HP_FAIR and sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', ba, -min(HP_QTY, sell_cap)))
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int, ts: int) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        buy_cap = VE_LIMIT - pos
        sell_cap = VE_LIMIT + pos
        if ts >= EOD_TS:
            if pos > 0 and sell_cap > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', bb, -min(pos, EOD_QTY, sell_cap)))
            elif pos < 0 and buy_cap > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', ba, min(-pos, EOD_QTY, buy_cap)))
            return orders
        if pos < VE_CAP and buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', bb, min(VE_QTY, buy_cap)))
        if pos > -VE_CAP and sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', ba, -min(VE_QTY, sell_cap)))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        pos = state.position
        ts = state.timestamp
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p, ts)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, p, ts)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))