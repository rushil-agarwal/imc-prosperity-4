from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
import math
from statistics import median
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200, 'VEV_4000': 300, 'VEV_4500': 300, 'VEV_5000': 300, 'VEV_5100': 300, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300, 'VEV_6000': 300, 'VEV_6500': 300}
HP_LOOKBACK = 60
HP_HIST_MAX = 220
HP_ENTRY_Z = 2.0
HP_EXIT_Z = 0.35
HP_STOP_Z = 3.5
HP_MAX_HOLD = 120
HP_BASE_QTY = 40
HP_MAX_QTY = 120
HP_MIN_SPREAD = 14
HP_IMB_GATE = -0.2
VEV_QTY = 28
VEV_SELL_EDGES = {'VEV_6500': 0.0, 'VEV_6000': 0.0, 'VEV_5500': 0.5, 'VEV_5400': 0.5, 'VEV_5300': 1.0, 'VEV_5200': 1.5, 'VEV_5100': 2.0, 'VEV_5000': 3.0}

def _bb(od: OrderDepth):
    return max(od.buy_orders) if od.buy_orders else None

def _ba(od: OrderDepth):
    return min(od.sell_orders) if od.sell_orders else None

def _microprice(bb: int, ba: int, bv: int, av: int) -> float:
    d = bv + av
    if d <= 0:
        return (bb + ba) / 2.0
    return (ba * bv + bb * av) / d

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

    def _hydrogel(self, od: OrderDepth, pos: int, ts: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        bid_vol = abs(od.buy_orders[bb])
        ask_vol = abs(od.sell_orders[ba])
        spread = ba - bb
        mid = (bb + ba) / 2.0
        micro = _microprice(bb, ba, bid_vol, ask_vol)
        imbalance = (bid_vol - ask_vol) / max(1, bid_vol + ask_vol)
        mids = data.get('hp_mids', [])
        sprs = data.get('hp_spreads', [])
        if not isinstance(mids, list):
            mids = []
        if not isinstance(sprs, list):
            sprs = []
        mids.append(float(mid))
        sprs.append(int(spread))
        if len(mids) > HP_HIST_MAX:
            mids = mids[-HP_HIST_MAX:]
        if len(sprs) > HP_HIST_MAX:
            sprs = sprs[-HP_HIST_MAX:]
        data['hp_mids'] = mids
        data['hp_spreads'] = sprs
        if len(mids) < 8:
            return orders
        look = mids[-HP_LOOKBACK:] if len(mids) >= HP_LOOKBACK else mids[:]
        fair = median(look)
        fair += 0.12 * (micro - mid)
        residuals = [x - fair for x in look]
        mad = median([abs(r) for r in residuals]) if residuals else 1.0
        sigma = max(1.0, 1.4826 * mad)
        z = (mid - fair) / sigma
        spread_med = median(sprs[-40:]) if len(sprs) >= 5 else spread
        spread_ok = spread >= max(HP_MIN_SPREAD, int(round(spread_med)) - 1)
        entry_ts = data.get('hp_entry_ts', None)
        if pos == 0:
            entry_ts = None
            data['hp_entry_ts'] = None
        if pos != 0 and entry_ts is None:
            data['hp_entry_ts'] = ts
            entry_ts = ts
        age = 0
        if entry_ts is not None:
            age = ts - int(entry_ts)
        buy_cap = LIMITS['HYDROGEL_PACK'] - pos
        sell_cap = LIMITS['HYDROGEL_PACK'] + pos

        def long_price(strength: float) -> int:
            if strength >= 3.0:
                return ba
            px = int(round(fair - 0.25 * sigma))
            px = max(bb + 1, min(ba - 1, px))
            return px

        def short_price(strength: float) -> int:
            if strength >= 3.0:
                return bb
            px = int(round(fair + 0.25 * sigma))
            px = max(bb + 1, min(ba - 1, px))
            return px
        strength = max(0.0, abs(z) - HP_ENTRY_Z)
        if pos > 0:
            if z >= -HP_EXIT_Z or z <= -HP_STOP_Z or age >= HP_MAX_HOLD:
                orders.append(Order('HYDROGEL_PACK', bb, -pos))
                data['hp_entry_ts'] = None
                return orders
            if z <= -HP_ENTRY_Z and spread_ok and (imbalance >= HP_IMB_GATE) and (buy_cap > 0):
                desired = min(HP_MAX_QTY, int(HP_BASE_QTY + strength * 25.0))
                add_qty = min(max(0, desired - pos), buy_cap)
                if add_qty > 0:
                    orders.append(Order('HYDROGEL_PACK', long_price(strength), add_qty))
                    if data.get('hp_entry_ts') is None:
                        data['hp_entry_ts'] = ts
            return orders
        if pos < 0:
            if z <= HP_EXIT_Z or z >= HP_STOP_Z or age >= HP_MAX_HOLD:
                orders.append(Order('HYDROGEL_PACK', ba, -pos))
                data['hp_entry_ts'] = None
                return orders
            if z >= HP_ENTRY_Z and spread_ok and (imbalance <= -HP_IMB_GATE) and (sell_cap > 0):
                desired = min(HP_MAX_QTY, int(HP_BASE_QTY + strength * 25.0))
                add_qty = min(max(0, desired - abs(pos)), sell_cap)
                if add_qty > 0:
                    orders.append(Order('HYDROGEL_PACK', short_price(strength), -add_qty))
                    if data.get('hp_entry_ts') is None:
                        data['hp_entry_ts'] = ts
            return orders
        if z <= -HP_ENTRY_Z and spread_ok and (imbalance >= HP_IMB_GATE) and (buy_cap > 0):
            qty = min(buy_cap, min(HP_MAX_QTY, int(HP_BASE_QTY + strength * 25.0)))
            if qty > 0:
                orders.append(Order('HYDROGEL_PACK', long_price(strength), qty))
                data['hp_entry_ts'] = ts
        elif z >= HP_ENTRY_Z and spread_ok and (imbalance <= -HP_IMB_GATE) and (sell_cap > 0):
            qty = min(sell_cap, min(HP_MAX_QTY, int(HP_BASE_QTY + strength * 25.0)))
            if qty > 0:
                orders.append(Order('HYDROGEL_PACK', short_price(strength), -qty))
                data['hp_entry_ts'] = ts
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
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            orders: List[Order] = []
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p, state.timestamp, data)
            elif product == 'VEV_4000':
                orders = self._vev4000(od, p)
            elif product.startswith('VEV_'):
                orders = self._vev_snipe(product, od, p)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, self._save(data))