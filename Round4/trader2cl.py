from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200, 'VEV_4000': 300, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300}
HP_EMA_ALPHA = 2.0 / 101
HP_BOT_EDGE = 7.0
HP_QTY = 120
HP_SKEW = 25
VE_EMA_ALPHA = 2.0 / 201
VE_QTY = 55
VE_BOT_QTY = 30
VEV_SELL_EDGE = {'VEV_5200': 1.0, 'VEV_5300': 0.8, 'VEV_5400': 0.5, 'VEV_5500': 0.5}
VEV_QTY = 40
VEV_SKEW = 60
VEV4000_BOT_EDGE = 10.0
VEV4000_QTY = 20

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

    def _bot_signals(self, state: TradingState) -> dict:
        sig = {'mark01_buying_vev': False, 'mark14_buying_vev': False, 'mark67_buying_ve': False, 'mark49_selling_ve': False}
        mkt = getattr(state, 'market_trades', {}) or {}
        for product, trade_list in mkt.items():
            for t in trade_list:
                buyer = getattr(t, 'buyer', None)
                seller = getattr(t, 'seller', None)
                if product in VEV_SELL_EDGE:
                    if buyer == 'Mark 01':
                        sig['mark01_buying_vev'] = True
                    if buyer == 'Mark 14':
                        sig['mark14_buying_vev'] = True
                if product == 'VELVETFRUIT_EXTRACT':
                    if buyer == 'Mark 67':
                        sig['mark67_buying_ve'] = True
                    if seller == 'Mark 49':
                        sig['mark49_selling_ve'] = True
        return sig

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
        skew = int(max(-6, min(6, -pos / HP_SKEW)))
        our_bid = int(round(mid - HP_BOT_EDGE + skew))
        our_ask = int(round(ba - 1 + skew))
        if our_bid >= our_ask:
            return orders
        if buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_bid, min(HP_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_ask, -min(HP_QTY, sell_cap)))
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int, data: dict, sig: dict) -> List[Order]:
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
        if sig['mark67_buying_ve'] and sell_cap > VE_QTY:
            extra = min(VE_BOT_QTY, sell_cap - VE_QTY)
            if extra > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', bb, -extra))
        if sig['mark49_selling_ve'] and buy_cap > VE_QTY:
            extra = min(VE_BOT_QTY, buy_cap - VE_QTY)
            if extra > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', ba, extra))
        return orders

    def _vev_snipe(self, product: str, od: OrderDepth, pos: int, sig: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        edge = VEV_SELL_EDGE[product]
        lim = LIMITS[product]
        sell_cap = lim + pos
        skew = int(max(-4, min(4, -pos / VEV_SKEW)))
        sell_price = max(int(round(mid - edge + skew)), 1)
        if sell_cap > 0:
            orders.append(Order(product, sell_price, -min(VEV_QTY, sell_cap)))
        bot_active = sig['mark01_buying_vev'] or sig['mark14_buying_vev']
        if bot_active and sell_cap > VEV_QTY:
            extra = min(VEV_QTY, sell_cap - VEV_QTY)
            if extra > 0:
                aggressive_px = max(sell_price - 1, 1)
                orders.append(Order(product, aggressive_px, -extra))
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
        our_ask = int(round(ba - 1 + skew))
        if our_bid >= our_ask:
            return orders
        if buy_cap > 0:
            orders.append(Order('VEV_4000', our_bid, min(VEV4000_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VEV_4000', our_ask, -min(VEV4000_QTY, sell_cap)))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        pos = state.position
        sig = self._bot_signals(state)
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p, data)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, p, data, sig)
            elif product in VEV_SELL_EDGE:
                orders = self._vev_snipe(product, od, p, sig)
            elif product == 'VEV_4000':
                orders = self._vev4000(od, p)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))