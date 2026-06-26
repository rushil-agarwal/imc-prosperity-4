from datamodel import Order, OrderDepth, TradingState
from typing import List
LIMITS = {'EMERALDS': 80, 'TOMATOES': 80}
SPREAD = 2
ORDER_SIZE = 10

class Trader:

    def bid(self):
        return 15

    def run(self, state: TradingState):
        result = {}
        for product in state.order_depths:
            od = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = LIMITS.get(product, 20)
            fair = self.microprice(od)
            if fair is None:
                continue
            result[product] = self.make_orders(product, fair, pos, limit, od)
        return (result, 0, '')

    def microprice(self, od: OrderDepth):
        if not od.buy_orders or not od.sell_orders:
            return None
        best_bid = max(od.buy_orders)
        best_ask = min(od.sell_orders)
        bid_vol = od.buy_orders[best_bid]
        ask_vol = -od.sell_orders[best_ask]
        return (best_ask * bid_vol + best_bid * ask_vol) / (bid_vol + ask_vol)

    def make_orders(self, product, fair, position, limit, od: OrderDepth):
        orders = []
        skew = -round(position / limit * SPREAD)
        for ask, qty in sorted(od.sell_orders.items()):
            if ask < fair:
                cap = limit - position
                if cap <= 0:
                    break
                filled = min(-qty, cap)
                orders.append(Order(product, ask, filled))
                position += filled
        for bid, qty in sorted(od.buy_orders.items(), reverse=True):
            if bid > fair:
                cap = limit + position
                if cap <= 0:
                    break
                filled = min(qty, cap)
                orders.append(Order(product, bid, -filled))
                position -= filled
        buy_p = round(fair) - SPREAD + skew
        sell_p = round(fair) + SPREAD + skew
        if limit - position > 0:
            orders.append(Order(product, buy_p, min(ORDER_SIZE, limit - position)))
        if limit + position > 0:
            orders.append(Order(product, sell_p, -min(ORDER_SIZE, limit + position)))
        return orders