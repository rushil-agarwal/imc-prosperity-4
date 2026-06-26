from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200}
LIQUID_VEV = {'VEV_5000', 'VEV_5100', 'VEV_5200', 'VEV_5300', 'VEV_5400', 'VEV_5500'}
VEV_QTY = 180
VEV_SKEW_PER = 5
VEV_MAX_SKEW = 12
VE_QTY = 160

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
            if product not in LIQUID_VEV:
                continue
            p = pos.get(product, 0)
            bb = _bb(od)
            ba = _ba(od)
            if bb is None or ba is None:
                continue
            buy_cap = 300 - p
            sell_cap = 300 + p
            skew = int(max(-VEV_MAX_SKEW, min(VEV_MAX_SKEW, -p / VEV_SKEW_PER)))
            our_bid = int(bb + 1 + skew)
            our_ask = int(ba - 1 + skew)
            if our_bid < our_ask:
                if buy_cap > 0:
                    result.setdefault(product, []).append(Order(product, our_bid, min(VEV_QTY, buy_cap)))
                if sell_cap > 0:
                    result.setdefault(product, []).append(Order(product, our_ask, -min(VEV_QTY, sell_cap)))
        if ve_od and S > 0.0:
            total_delta = 0.0
            for product, p in pos.items():
                if product in LIQUID_VEV:
                    total_delta += p * 0.5
            ve_pos = pos.get('VELVETFRUIT_EXTRACT', 0)
            target_ve = max(-200, min(200, -int(round(total_delta * 1.4))))
            needed = target_ve - ve_pos
            bb = _bb(ve_od)
            ba = _ba(ve_od)
            if bb and ba:
                if needed > 6:
                    q = min(needed, 160, 200 - ve_pos)
                    if q > 0:
                        result.setdefault('VELVETFRUIT_EXTRACT', []).append(Order('VELVETFRUIT_EXTRACT', ba, q))
                elif needed < -6:
                    q = min(-needed, 160, 200 + ve_pos)
                    if q > 0:
                        result.setdefault('VELVETFRUIT_EXTRACT', []).append(Order('VELVETFRUIT_EXTRACT', bb, -q))
        return (result, 0, json.dumps(data))