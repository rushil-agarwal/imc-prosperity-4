from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
import math
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200, 'VEV_4000': 300, 'VEV_4500': 300, 'VEV_5000': 300, 'VEV_5100': 300, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300, 'VEV_6000': 300, 'VEV_6500': 300}
HP_QTY = 60
HP_EDGE = 7.0
VE_QTY = 55
VE_EDGE = 2.0
VEV_QTY = 28
VEV_SELL_EDGES = {'VEV_6500': 0.0, 'VEV_6000': 0.0, 'VEV_5500': 0.5, 'VEV_5400': 0.5, 'VEV_5300': 1.0, 'VEV_5200': 1.5, 'VEV_5100': 2.0, 'VEV_5000': 3.0}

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
        lim = LIMITS['HYDROGEL_PACK']
        buy_cap = lim - pos
        low_key = 'hp_low'
        prev_low = float(data.get(low_key, mid))
        if mid < prev_low - 1.0:
            if pos > 0:
                orders.append(Order('HYDROGEL_PACK', bb, -pos))
            data[low_key] = mid
            if buy_cap > 0:
                buy_price = int(round(mid - HP_EDGE))
                orders.append(Order('HYDROGEL_PACK', buy_price, min(HP_QTY, buy_cap)))
            return orders
        if mid <= prev_low + 2.0 and buy_cap > 0:
            buy_price = int(round(mid - HP_EDGE))
            orders.append(Order('HYDROGEL_PACK', buy_price, min(HP_QTY, buy_cap)))
        data[low_key] = min(prev_low, mid)
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        lim = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = lim - pos
        low_key = 've_low'
        prev_low = float(data.get(low_key, mid))
        if mid < prev_low - 1.0:
            if pos > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', bb, -pos))
            data[low_key] = mid
            if buy_cap > 0:
                buy_price = int(round(mid - VE_EDGE))
                orders.append(Order('VELVETFRUIT_EXTRACT', buy_price, min(VE_QTY, buy_cap)))
            return orders
        if mid <= prev_low + 1.0 and buy_cap > 0:
            buy_price = int(round(mid - VE_EDGE))
            orders.append(Order('VELVETFRUIT_EXTRACT', buy_price, min(VE_QTY, buy_cap)))
        data[low_key] = min(prev_low, mid)
        return orders

    def _vev_snipe(self, product: str, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        lim = LIMITS.get(product, 300)
        sell_cap = lim + pos
        if sell_cap <= 0:
            return orders
        edge = VEV_SELL_EDGES.get(product, 2.0)
        sell_price = 0 if product in ['VEV_6000', 'VEV_6500'] else int(mid - edge)
        qty = min(VEV_QTY * (5 if product in ['VEV_6000', 'VEV_6500'] else 3), sell_cap)
        orders.append(Order(product, sell_price, -qty))
        return orders

    def _vev4000(self, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        lim = LIMITS['VEV_4000']
        buy_cap = lim - pos
        sell_cap = lim + pos
        if buy_cap > 0:
            orders.append(Order('VEV_4000', int(round(mid - 10.0)), min(25, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VEV_4000', int(round(ba - 1)), -min(25, sell_cap)))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        pos = state.position
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            orders: List[Order] = []
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p, data)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, p, data)
            elif product == 'VEV_4000':
                orders = self._vev4000(od, p)
            elif product.startswith('VEV_'):
                orders = self._vev_snipe(product, od, p)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))