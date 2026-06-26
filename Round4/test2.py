from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200, 'VEV_4000': 300, 'VEV_4500': 300, 'VEV_5000': 300, 'VEV_5100': 300, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300, 'VEV_6000': 300, 'VEV_6500': 300}
VEV_QTY = 28
VEV_SELL_EDGES = {'VEV_6500': 0.0, 'VEV_6000': 0.0, 'VEV_5500': 0.5, 'VEV_5400': 0.5, 'VEV_5300': 1.0, 'VEV_5200': 1.5, 'VEV_5100': 2.0, 'VEV_5000': 3.0}

def _bb(od: OrderDepth):
    return max(od.buy_orders.keys()) if od.buy_orders else None

def _ba(od: OrderDepth):
    return min(od.sell_orders.keys()) if od.sell_orders else None

class Trader:

    def _load(self, raw: str) -> dict:
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _save(self, data: dict) -> str:
        try:
            return json.dumps(data)
        except Exception:
            return '{}'

    def _hydrogel_alpha(self, od: OrderDepth, pos: int, net_vev: int) -> List[Order]:
        orders: List[Order] = []
        best_bid = _bb(od)
        best_ask = _ba(od)
        if best_bid is None or best_ask is None:
            return orders
        my_bid = best_bid + 1
        my_ask = best_ask - 1
        if net_vev > 0:
            my_ask = best_ask - 1
            my_bid = best_bid - 2
        elif net_vev < 0:
            my_bid = best_bid + 1
            my_ask = best_ask + 2
        else:
            skew = int(pos / 20.0)
            my_bid -= skew
            my_ask -= skew
        if pos >= LIMITS['HYDROGEL_PACK'] - 10:
            my_ask = best_ask - 2
        elif pos <= -LIMITS['HYDROGEL_PACK'] + 10:
            my_bid = best_bid + 2
        if my_bid >= my_ask:
            my_ask = my_bid + 1
        buy_cap = LIMITS['HYDROGEL_PACK'] - pos
        sell_cap = LIMITS['HYDROGEL_PACK'] + pos
        if buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', int(my_bid), buy_cap))
        if sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', int(my_ask), -sell_cap))
        return orders

    def _velvetfruit_alpha(self, od: OrderDepth, pos: int) -> List[Order]:
        orders: List[Order] = []
        best_bid = _bb(od)
        best_ask = _ba(od)
        if best_bid is None or best_ask is None:
            return orders
        my_bid = best_bid + 1
        my_ask = best_ask - 1
        skew = int(pos / 30.0)
        my_bid -= skew
        my_ask -= skew
        if my_bid >= my_ask:
            my_ask = my_bid + 1
        buy_cap = LIMITS['VELVETFRUIT_EXTRACT'] - pos
        sell_cap = LIMITS['VELVETFRUIT_EXTRACT'] + pos
        if buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', int(my_bid), buy_cap))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', int(my_ask), -sell_cap))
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
        qty = min(VEV_QTY * (3 if product in ['VEV_6000', 'VEV_6500'] else 2), sell_cap)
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
        hydro_signal = data.get('hydro_signal', [])
        for t in state.market_trades.get('VEV_4000', []):
            if t.buyer == 'Mark 38':
                hydro_signal.append([state.timestamp, t.quantity])
            elif t.seller == 'Mark 38':
                hydro_signal.append([state.timestamp, -t.quantity])
        cutoff = state.timestamp - 25000
        hydro_signal = [h for h in hydro_signal if h[0] > cutoff]
        data['hydro_signal'] = hydro_signal
        net_vev = sum((h[1] for h in hydro_signal))
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            orders: List[Order] = []
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel_alpha(od, p, net_vev)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit_alpha(od, p)
            elif product == 'VEV_4000':
                orders = self._vev4000(od, p)
            elif product.startswith('VEV_'):
                orders = self._vev_snipe(product, od, p)
            if orders:
                result[product] = orders
        return (result, 0, self._save(data))