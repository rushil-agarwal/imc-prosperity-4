from datamodel import Order, OrderDepth, TradingState
from typing import List
import json
import numpy as np
LIMITS = {'EMERALDS': 80, 'TOMATOES': 80}
SOFT_LIMIT = 40
EMA_ALPHA = 0.15
Z_WINDOW = 20
Z_THRESH = 1.5
BASE_SIZE = 15
UNWIND_SIZE = 30

class Trader:

    def run(self, state: TradingState):
        result = {}
        ts = {}
        if state.traderData:
            try:
                ts = json.loads(state.traderData)
            except:
                pass
        for product in state.order_depths:
            od = state.order_depths[product]
            pos = state.position.get(product, 0)
            if product == 'EMERALDS':
                result[product] = self.trade_emeralds(od, pos)
            elif product == 'TOMATOES':
                result[product], ts = self.trade_tomatoes(od, pos, ts)
        return (result, 0, json.dumps(ts))

    def trade_emeralds(self, od: OrderDepth, pos: int):
        orders = []
        limit = LIMITS['EMERALDS']
        if not od.buy_orders or not od.sell_orders:
            return orders
        best_bid = max(od.buy_orders)
        best_ask = min(od.sell_orders)
        mid = (best_bid + best_ask) / 2
        our_bid = best_bid + 1
        our_ask = best_ask - 1
        if pos > SOFT_LIMIT + 10:
            orders.append(Order('EMERALDS', best_bid, -min(UNWIND_SIZE, pos + limit)))
            return orders
        if pos < -(SOFT_LIMIT + 10):
            orders.append(Order('EMERALDS', best_ask, min(UNWIND_SIZE, limit - pos)))
            return orders
        buy_cap = SOFT_LIMIT - pos
        sell_cap = SOFT_LIMIT + pos
        if buy_cap > 0:
            orders.append(Order('EMERALDS', our_bid, min(BASE_SIZE, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('EMERALDS', our_ask, -min(BASE_SIZE, sell_cap)))
        return orders

    def trade_tomatoes(self, od: OrderDepth, pos: int, ts: dict):
        orders = []
        limit = LIMITS['TOMATOES']
        if not od.buy_orders or not od.sell_orders:
            return (orders, ts)
        best_bid = max(od.buy_orders)
        best_ask = min(od.sell_orders)
        mid = (best_bid + best_ask) / 2
        ema = ts.get('tom_ema', mid)
        ema = EMA_ALPHA * mid + (1 - EMA_ALPHA) * ema
        ts['tom_ema'] = ema
        hist = ts.get('tom_hist', [])
        hist.append(mid)
        if len(hist) > Z_WINDOW:
            hist = hist[-Z_WINDOW:]
        ts['tom_hist'] = hist
        if len(hist) >= 5:
            roll_mean = np.mean(hist)
            roll_std = np.std(hist)
            zscore = (mid - roll_mean) / roll_std if roll_std > 0 else 0.0
        else:
            zscore = 0.0
        fair = ema
        if pos > SOFT_LIMIT + 10:
            orders.append(Order('TOMATOES', best_bid, -min(UNWIND_SIZE, pos + limit)))
            return (orders, ts)
        if pos < -(SOFT_LIMIT + 10):
            orders.append(Order('TOMATOES', best_ask, min(UNWIND_SIZE, limit - pos)))
            return (orders, ts)
        base_spread = 2
        if zscore > Z_THRESH:
            buy_spread = base_spread + 1
            sell_spread = base_spread - 1
        elif zscore < -Z_THRESH:
            buy_spread = base_spread - 1
            sell_spread = base_spread + 1
        else:
            buy_spread = base_spread
            sell_spread = base_spread
        skew = -round(pos / SOFT_LIMIT * base_spread)
        skew = max(-base_spread, min(base_spread, skew))
        buy_p = round(fair) - buy_spread + skew
        sell_p = round(fair) + sell_spread + skew
        buy_cap = SOFT_LIMIT - pos
        sell_cap = SOFT_LIMIT + pos
        for ask, qty in sorted(od.sell_orders.items()):
            if ask < fair - base_spread:
                cap = min(buy_cap, limit - pos)
                if cap <= 0:
                    break
                filled = min(-qty, cap)
                orders.append(Order('TOMATOES', ask, filled))
                pos += filled
                buy_cap -= filled
        for bid, qty in sorted(od.buy_orders.items(), reverse=True):
            if bid > fair + base_spread:
                cap = min(sell_cap, limit + pos)
                if cap <= 0:
                    break
                filled = min(qty, cap)
                orders.append(Order('TOMATOES', bid, -filled))
                pos -= filled
                sell_cap -= filled
        if buy_cap > 0:
            orders.append(Order('TOMATOES', buy_p, min(BASE_SIZE, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('TOMATOES', sell_p, -min(BASE_SIZE, sell_cap)))
        return (orders, ts)