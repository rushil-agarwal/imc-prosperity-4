from datamodel import Order, OrderDepth, TradingState
from typing import List
LIMITS = {'EMERALDS': 80, 'TOMATOES': 80}
SPREAD = 2
ORDER_SIZE = 10
IMBALANCE_COEFF = 4.0

class Trader:

    def bid(self):
        return 15

    def run(self, state: TradingState):
        result = {}
        for product in state.order_depths:
            od = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = LIMITS.get(product, 20)
            fair = self.ob_imbalance_fair(od)
            if fair is None:
                continue
            result[product] = self.make_orders(product, fair, pos, limit, od)
        return (result, 0, '')

    def ob_imbalance_fair(self, od: OrderDepth):
        if not od.buy_orders or not od.sell_orders:
            return None
        mid = (max(od.buy_orders) + min(od.sell_orders)) / 2
        total_bid_vol = sum(od.buy_orders.values())
        total_ask_vol = sum((-v for v in od.sell_orders.values()))
        total_vol = total_bid_vol + total_ask_vol
        if total_vol == 0:
            return mid
        imbalance = (total_bid_vol - total_ask_vol) / total_vol
        return mid + IMBALANCE_COEFF * imbalance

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