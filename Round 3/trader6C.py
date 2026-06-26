from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json, math
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200, 'VEV_4000': 300}
HP_ALPHA = 2.0 / 101
HP_QTY = 30
HP_SKEW_PER = 25
HP_MAX_SKEW = 6
HP_FAIR = 10000
VE_ALPHA = 2.0 / 201
VE_QTY = 25
VE_SKEW_PER = 35
VE_MAX_SKEW = 4
VEV4000_SIG = 0.6
VEV4000_EDGE = 9
VEV4000_QTY = 15
VEV4000_SKEW = 60
TTE = 5.0 / 252.0

def _bb(od: OrderDepth):
    return max(od.buy_orders) if od.buy_orders else None

def _ba(od: OrderDepth):
    return min(od.sell_orders) if od.sell_orders else None

def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / 1.4142135623730951))

def _bs_call(S: float, K: float, T: float, sigma: float) -> float:
    if T <= 0.0 or S <= 0.0 or sigma <= 0.0:
        return max(S - K, 0.0)
    sqT = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + 0.5 * sigma * sigma * T) / sqT
    return S * _ncdf(d1) - K * _ncdf(d1 - sqT)

def _bs_delta(S: float, K: float, T: float, sigma: float) -> float:
    if T <= 0.0:
        return 1.0 if S > K else 0.0
    if S <= 0.0 or sigma <= 0.0:
        return 1.0 if S > K else 0.5
    sqT = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + 0.5 * sigma * sigma * T) / sqT
    return _ncdf(d1)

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
        ema = HP_ALPHA * mid + (1.0 - HP_ALPHA) * ema
        data['hp_ema'] = ema
        fair = min(float(HP_FAIR), ema + 15.0)
        lim = LIMITS['HYDROGEL_PACK']
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-HP_MAX_SKEW, min(HP_MAX_SKEW, -pos / HP_SKEW_PER)))
        our_bid = min(int(bb + 1 + skew), int(fair))
        our_ask = max(int(ba - 1 + skew), int(fair) + 1)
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
        ema = VE_ALPHA * mid + (1.0 - VE_ALPHA) * ema
        data['ve_ema'] = ema
        lim = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-VE_MAX_SKEW, min(VE_MAX_SKEW, -pos / VE_SKEW_PER)))
        our_bid = min(int(bb + 1 + skew), int(ema))
        our_ask = max(int(ba - 1 + skew), int(ema) + 1)
        if our_bid >= ba or our_ask <= bb or our_bid >= our_ask:
            return orders
        if buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_bid, min(VE_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_ask, -min(VE_QTY, sell_cap)))
        return orders

    def _vev4000(self, od: OrderDepth, pos: int, S: float, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None or S <= 0.0:
            return orders
        fair = _bs_call(S, 4000.0, TTE, VEV4000_SIG)
        delta = _bs_delta(S, 4000.0, TTE, VEV4000_SIG)
        data['d4000'] = delta
        lim = LIMITS['VEV_4000']
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-6, min(6, -pos / VEV4000_SKEW)))
        bid_px = max(int(round(fair - VEV4000_EDGE + skew)), 1)
        ask_px = int(round(fair + VEV4000_EDGE + skew))
        if ask_px <= bid_px:
            ask_px = bid_px + 1
        if buy_cap > 0:
            orders.append(Order('VEV_4000', bid_px, min(VEV4000_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VEV_4000', ask_px, -min(VEV4000_QTY, sell_cap)))
        return orders

    def _delta_hedge(self, od: OrderDepth, ve_pos: int, data: dict, all_pos: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        vev4000_pos = all_pos.get('VEV_4000', 0)
        delta = data.get('d4000', 1.0)
        target_ve = -int(round(vev4000_pos * delta))
        ve_lim = LIMITS['VELVETFRUIT_EXTRACT']
        target_ve = max(-ve_lim, min(ve_lim, target_ve))
        needed = target_ve - ve_pos
        if needed > 4:
            qty = min(needed, 25, ve_lim - ve_pos)
            if qty > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', ba, qty))
        elif needed < -4:
            qty = min(-needed, 25, ve_lim + ve_pos)
            if qty > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', bb, -qty))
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
            if bb and ba:
                S = (bb + ba) / 2.0
        if S <= 0.0:
            S = data.get('ve_ema', 5250.0)
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p, data)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, p, data)
            elif product == 'VEV_4000':
                orders = self._vev4000(od, p, S, data)
            else:
                continue
            if orders:
                result[product] = orders
        if ve_od and S > 0.0:
            ve_pos = pos.get('VELVETFRUIT_EXTRACT', 0)
            hedge = self._delta_hedge(ve_od, ve_pos, data, pos)
            if hedge:
                existing = result.get('VELVETFRUIT_EXTRACT', [])
                result['VELVETFRUIT_EXTRACT'] = existing + hedge
        return (result, 0, json.dumps(data))