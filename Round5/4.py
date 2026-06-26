from typing import Dict, List
from datamodel import Order, TradingState, Symbol

class Trader:

    def __init__(self):
        self.limit = 10

    def run(self, state: TradingState) -> tuple[Dict[Symbol, List[Order]], int, str]:
        result = {}
        for product, depth in state.order_depths.items():
            if not depth.buy_orders or not depth.sell_orders:
                continue
            best_bid = max(depth.buy_orders.keys())
            best_ask = min(depth.sell_orders.keys())
            spread = best_ask - best_bid
            pos = state.position.get(product, 0)
            skew_factor = spread * 0.4
            skew = int(pos / self.limit * skew_factor)
            our_bid = best_bid + 1 - skew
            our_ask = best_ask - 1 - skew
            our_bid = min(our_bid, best_ask - 1)
            our_ask = max(our_ask, best_bid + 1)
            if our_bid >= our_ask:
                our_bid = our_ask - 1
            b_vol = self.limit - pos
            a_vol = -self.limit - pos
            orders = []
            if b_vol > 0:
                orders.append(Order(product, our_bid, b_vol))
            if a_vol < 0:
                orders.append(Order(product, our_ask, a_vol))
            result[product] = orders
        return (result, 0, '')