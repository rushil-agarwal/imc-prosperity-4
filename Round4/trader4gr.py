from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json, math
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300, 'VEV_6000': 300, 'VEV_6500': 300, 'VEV_4000': 300}
HP_EMA_ALPHA = 2.0 / 101
HP_QTY = 60
HP_BOT_EDGE = 7.0
VE_EMA_ALPHA = 2.0 / 201
VE_QTY = 55
VEV_QTY = 28
VEV_BOT_EDGE_55 = 0.5
VEV_BOT_EDGE_53 = 1.0
VEV_BOT_EDGE_52 = 1.5
VEV4000_BOT_EDGE = 10.0
VEV4000_QTY = 20
TTE_DAYS = 5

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
        lim = LIMITS['HYDROGEL_PACK']
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-6, min(6, -pos / 25)))
        our_bid = int(round(mid - HP_BOT_EDGE + skew))
        our_ask = int(round(ba - 1 + skew))
        if our_bid >= our_ask:
            return orders
        if buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_bid, min(HP_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_ask, -min(HP_QTY, sell_cap)))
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
        lim = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-5, min(5, -pos / 35)))
        our_bid = min(int(bb + 1 + skew), int(ema))
        our_ask = max(int(ba - 1 + skew), int(ema) + 1)
        if our_bid >= ba or our_ask <= bb or our_bid >= our_ask:
            return orders
        if buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_bid, min(VE_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_ask, -min(VE_QTY, sell_cap)))
        return orders

    def _vev_options_snipe(self, product: str, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        lim = LIMITS.get(product, 300)
        sell_cap = lim + pos
        if product in ['VEV_6000', 'VEV_6500']:
            sell_price = 0
        elif product in ['VEV_5500', 'VEV_5400']:
            sell_price = int(round(mid - VEV_BOT_EDGE_55))
        elif product == 'VEV_5300':
            sell_price = int(round(mid - VEV_BOT_EDGE_53))
        elif product == 'VEV_5200':
            sell_price = int(round(mid - VEV_BOT_EDGE_52))
        else:
            sell_price = int(round(mid - 0.5))
        if sell_cap > 0:
            orders.append(Order(product, sell_price, -min(VEV_QTY * 2, sell_cap)))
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
        skew = int(max(-6, min(6, -pos / 60)))
        our_bid = int(round(mid - VEV4000_BOT_EDGE + skew))
        if buy_cap > 0:
            orders.append(Order('VEV_4000', our_bid, min(VEV4000_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VEV_4000', int(round(ba - 1 + skew)), -min(VEV4000_QTY, sell_cap)))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        pos = state.position
        ve_od = state.order_depths.get('VELVETFRUIT_EXTRACT')
        S = 0.0
        if ve_od:
            bb = _bb(ve_od)
            ba = _ba(ve_od)
            if bb is not None and ba is not None:
                S = (bb + ba) / 2.0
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
                orders = self._vev_options_snipe(product, od, p)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))

    def _vev_options_snipe(self, product: str, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        lim = LIMITS.get(product, 300)
        sell_cap = lim + pos
        if product in ['VEV_6000', 'VEV_6500']:
            sell_price = 0
        elif product in ['VEV_5500', 'VEV_5400']:
            sell_price = int(round(mid - VEV_BOT_EDGE_55))
        elif product == 'VEV_5300':
            sell_price = int(round(mid - VEV_BOT_EDGE_53))
        elif product == 'VEV_5200':
            sell_price = int(round(mid - VEV_BOT_EDGE_52))
        else:
            sell_price = int(round(mid - 0.5))
        if sell_cap > 0:
            orders.append(Order(product, sell_price, -min(VEV_QTY * 2, sell_cap)))
        return orders