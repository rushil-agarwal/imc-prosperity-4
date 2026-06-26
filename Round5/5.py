from datamodel import OrderDepth, TradingState, Order
from typing import Dict, List
EXCLUDED = {'UV_VISOR_MAGENTA', 'GALAXY_SOUNDS_DARK_MATTER', 'MICROCHIP_TRIANGLE'}
POS_LIMIT = 10
SKEW_MULT = 0.4

class Trader:

    def run(self, state: TradingState):
        result: Dict[str, List[Order]] = {}
        for product, depth in state.order_depths.items():
            if product in EXCLUDED:
                continue
            if not depth.buy_orders or not depth.sell_orders:
                continue
            best_bid = max(depth.buy_orders.keys())
            best_ask = min(depth.sell_orders.keys())
            spread = best_ask - best_bid
            if spread < 2:
                continue
            pos = state.position.get(product, 0)
            skew = int(pos / POS_LIMIT * spread * SKEW_MULT)
            our_bid = best_bid + 1 - skew
            our_ask = best_ask - 1 - skew
            our_bid = min(our_bid, best_ask - 1)
            our_ask = max(our_ask, best_bid + 1)
            if our_bid >= our_ask:
                our_bid = our_ask - 1
            b_vol = POS_LIMIT - pos
            a_vol = -POS_LIMIT - pos
            orders: List[Order] = []
            if b_vol > 0:
                orders.append(Order(product, our_bid, b_vol))
            if a_vol < 0:
                orders.append(Order(product, our_ask, a_vol))
            if orders:
                result[product] = orders
        return (result, 0, '')