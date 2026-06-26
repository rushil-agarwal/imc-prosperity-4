from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200}

class Trader:

    def __init__(self):
        self.hydro_ema = None
        self.velvet_ema = None
        self.alpha = 0.085

    def _load(self, raw: str) -> dict:
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _bb(self, od: OrderDepth):
        return max(od.buy_orders) if od.buy_orders else None

    def _ba(self, od: OrderDepth):
        return min(od.sell_orders) if od.sell_orders else None

    def _hydrogel(self, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        bb = self._bb(od)
        ba = self._ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        if self.hydro_ema is None:
            self.hydro_ema = mid
        else:
            self.hydro_ema = self.alpha * mid + (1 - self.alpha) * self.hydro_ema
        fair = self.hydro_ema
        bid_vol = sum(od.buy_orders.values())
        ask_vol = sum(od.sell_orders.values())
        total_vol = bid_vol + ask_vol + 1e-06
        imbalance = (bid_vol - ask_vol) / total_vol
        skew = int(max(-45, min(45, imbalance * 32 - pos * 2.5)))
        our_bid = int(round(fair - 5 + skew))
        our_ask = int(round(fair + 5 + skew))
        if our_bid >= our_ask:
            return orders
        buy_cap = LIMITS['HYDROGEL_PACK'] - pos
        sell_cap = LIMITS['HYDROGEL_PACK'] + pos
        if buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_bid, min(140, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_ask, -min(140, sell_cap)))
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        bb = self._bb(od)
        ba = self._ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        if self.velvet_ema is None:
            self.velvet_ema = mid
        else:
            self.velvet_ema = self.alpha * mid + (1 - self.alpha) * self.velvet_ema
        bid_vol = sum(od.buy_orders.values())
        ask_vol = sum(od.sell_orders.values())
        total_vol = bid_vol + ask_vol + 1e-06
        microprice = (bb * ask_vol + ba * bid_vol) / total_vol
        imbalance = (bid_vol - ask_vol) / total_vol
        skew = int(max(-40, min(40, imbalance * 35 - pos * 2.2)))
        our_bid = int(round(microprice - 4 + skew))
        our_ask = int(round(microprice + 4 + skew))
        if our_bid >= our_ask:
            return orders
        buy_cap = LIMITS['VELVETFRUIT_EXTRACT'] - pos
        sell_cap = LIMITS['VELVETFRUIT_EXTRACT'] + pos
        if buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_bid, min(100, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_ask, -min(130, sell_cap)))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        pos = state.position
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            orders: List[Order] = []
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, p)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))