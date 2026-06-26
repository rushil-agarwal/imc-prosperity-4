from datamodel import Order, OrderDepth, TradingState
from typing import List
import json
import numpy as np
LIMITS = {'EMERALDS': 80, 'TOMATOES': 80}
SPREAD = 2
ORDER_SIZE = 10
REGRESSION_WINDOW = 30

class Trader:

    def run(self, state: TradingState):
        result = {}
        trader_state = {}
        if state.traderData:
            try:
                trader_state = json.loads(state.traderData)
            except:
                pass
        for product in state.order_depths:
            od = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = LIMITS.get(product, 20)
            mid = self.get_mid(od)
            if mid is None:
                continue
            history = trader_state.get(f'{product}_hist', [])
            history.append(mid)
            if len(history) > REGRESSION_WINDOW:
                history = history[-REGRESSION_WINDOW:]
            trader_state[f'{product}_hist'] = history
            if len(history) < 5:
                fair = mid
            else:
                x = np.arange(len(history))
                slope, intercept = np.polyfit(x, history, 1)
                fair = slope * len(history) + intercept
            result[product] = self.make_orders(product, fair, pos, limit, od)
        return (result, 0, json.dumps(trader_state))

    def get_mid(self, od: OrderDepth):
        if od.buy_orders and od.sell_orders:
            return (max(od.buy_orders) + min(od.sell_orders)) / 2
        return None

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