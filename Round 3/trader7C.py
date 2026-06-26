from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
HP_EMA_ALPHA = 2.0 / 1001
HP_BUY_OFF = 30
HP_SELL_OFF = 30
HP_EXIT_OFF = 3
HP_QTY = 200
HP_LIMIT = 200
EOD_TS = 900000
EOD_QTY = 50
VE_EMA_ALPHA = 2.0 / 51
VE_LIMIT = 200
VE_QTY = 15
VE_SKEW_PER = 40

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

    def _hydrogel(self, od: OrderDepth, pos: int, ts: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        ema = data.get('hp_ema', mid)
        ema = HP_EMA_ALPHA * mid + (1.0 - HP_EMA_ALPHA) * ema
        data['hp_ema'] = ema
        buy_cap = HP_LIMIT - pos
        sell_cap = HP_LIMIT + pos
        if ts >= EOD_TS:
            if pos > 0 and sell_cap > 0:
                orders.append(Order('HYDROGEL_PACK', bb, -min(pos, EOD_QTY, sell_cap)))
            elif pos < 0 and buy_cap > 0:
                orders.append(Order('HYDROGEL_PACK', ba, min(-pos, EOD_QTY, buy_cap)))
            return orders
        if ba <= ema - HP_BUY_OFF and buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', ba, min(HP_QTY, buy_cap)))
        if bb >= ema + HP_SELL_OFF and sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', bb, -min(HP_QTY, sell_cap)))
        if pos > 0 and bb >= ema - HP_EXIT_OFF and (sell_cap > 0):
            orders.append(Order('HYDROGEL_PACK', bb, -min(pos, HP_QTY, sell_cap)))
        if pos < 0 and ba <= ema + HP_EXIT_OFF and (buy_cap > 0):
            orders.append(Order('HYDROGEL_PACK', ba, min(-pos, HP_QTY, buy_cap)))
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int, ts: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        ema = data.get('ve_ema', mid)
        ema = VE_EMA_ALPHA * mid + (1.0 - VE_EMA_ALPHA) * ema
        data['ve_ema'] = ema
        buy_cap = VE_LIMIT - pos
        sell_cap = VE_LIMIT + pos
        if ts >= EOD_TS:
            if pos > 0 and sell_cap > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', bb, -min(pos, EOD_QTY, sell_cap)))
            elif pos < 0 and buy_cap > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', ba, min(-pos, EOD_QTY, buy_cap)))
            return orders
        skew = int(max(-4, min(4, -pos / VE_SKEW_PER)))
        our_bid = int(bb + 1 + skew)
        our_ask = int(ba - 1 + skew)
        if our_bid >= ba or our_ask <= bb or our_bid >= our_ask:
            return orders
        if buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_bid, min(VE_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_ask, -min(VE_QTY, sell_cap)))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        pos = state.position
        ts = state.timestamp
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p, ts, data)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, p, ts, data)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))