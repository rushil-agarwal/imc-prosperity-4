from datamodel import OrderDepth, TradingState, Order
from typing import List
import json
LIMITS = {'EMERALDS': 80, 'TOMATOES': 80}
EMERALDS_FAIR = 10000
EMERALDS_SPREAD = 2
EMERALDS_ORDER_SIZE = 10
TOMATOES_EMA_ALPHA = 0.1
TOMATOES_SPREAD = 2
TOMATOES_ORDER_SIZE = 10

class Trader:

    def bid(self):
        return 15

    def run(self, state: TradingState):
        result = {}
        trader_state = {}
        if state.traderData:
            try:
                trader_state = json.loads(state.traderData)
            except:
                trader_state = {}
        for product in state.order_depths:
            order_depth: OrderDepth = state.order_depths[product]
            orders: List[Order] = []
            position = state.position.get(product, 0)
            limit = LIMITS.get(product, 20)
            if product == 'EMERALDS':
                orders = self.trade_emeralds(order_depth, position, limit)
            elif product == 'TOMATOES':
                orders, trader_state = self.trade_tomatoes(order_depth, position, limit, trader_state)
            result[product] = orders
        return (result, 0, json.dumps(trader_state))

    def trade_emeralds(self, order_depth: OrderDepth, position: int, limit: int):
        orders = []
        fair = EMERALDS_FAIR
        for ask_price, ask_qty in sorted(order_depth.sell_orders.items()):
            if ask_price < fair:
                buy_capacity = limit - position
                if buy_capacity <= 0:
                    break
                qty = min(-ask_qty, buy_capacity)
                orders.append(Order('EMERALDS', ask_price, qty))
                position += qty
        for bid_price, bid_qty in sorted(order_depth.buy_orders.items(), reverse=True):
            if bid_price > fair:
                sell_capacity = limit + position
                if sell_capacity <= 0:
                    break
                qty = min(bid_qty, sell_capacity)
                orders.append(Order('EMERALDS', bid_price, -qty))
                position -= qty
        skew = -round(position / limit * EMERALDS_SPREAD)
        buy_price = fair - EMERALDS_SPREAD + skew
        sell_price = fair + EMERALDS_SPREAD + skew
        buy_capacity = limit - position
        sell_capacity = limit + position
        if buy_capacity > 0:
            orders.append(Order('EMERALDS', buy_price, min(EMERALDS_ORDER_SIZE, buy_capacity)))
        if sell_capacity > 0:
            orders.append(Order('EMERALDS', sell_price, -min(EMERALDS_ORDER_SIZE, sell_capacity)))
        return orders

    def trade_tomatoes(self, order_depth: OrderDepth, position: int, limit: int, trader_state: dict):
        orders = []
        if order_depth.buy_orders and order_depth.sell_orders:
            best_bid = max(order_depth.buy_orders.keys())
            best_ask = min(order_depth.sell_orders.keys())
            mid = (best_bid + best_ask) / 2
        elif order_depth.buy_orders:
            mid = max(order_depth.buy_orders.keys())
        elif order_depth.sell_orders:
            mid = min(order_depth.sell_orders.keys())
        else:
            return (orders, trader_state)
        ema = trader_state.get('tomatoes_ema', mid)
        ema = TOMATOES_EMA_ALPHA * mid + (1 - TOMATOES_EMA_ALPHA) * ema
        trader_state['tomatoes_ema'] = ema
        fair = ema
        for ask_price, ask_qty in sorted(order_depth.sell_orders.items()):
            if ask_price < fair - TOMATOES_SPREAD:
                buy_capacity = limit - position
                if buy_capacity <= 0:
                    break
                qty = min(-ask_qty, buy_capacity)
                orders.append(Order('TOMATOES', ask_price, qty))
                position += qty
        for bid_price, bid_qty in sorted(order_depth.buy_orders.items(), reverse=True):
            if bid_price > fair + TOMATOES_SPREAD:
                sell_capacity = limit + position
                if sell_capacity <= 0:
                    break
                qty = min(bid_qty, sell_capacity)
                orders.append(Order('TOMATOES', bid_price, -qty))
                position -= qty
        skew = -round(position / limit * TOMATOES_SPREAD)
        buy_price = round(fair) - TOMATOES_SPREAD + skew
        sell_price = round(fair) + TOMATOES_SPREAD + skew
        buy_capacity = limit - position
        sell_capacity = limit + position
        if buy_capacity > 0:
            orders.append(Order('TOMATOES', buy_price, min(TOMATOES_ORDER_SIZE, buy_capacity)))
        if sell_capacity > 0:
            orders.append(Order('TOMATOES', sell_price, -min(TOMATOES_ORDER_SIZE, sell_capacity)))
        return (orders, trader_state)