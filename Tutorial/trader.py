from datamodel import Order, OrderDepth, TradingState
from typing import List
import json
import numpy as np
LIMITS = {'EMERALDS': 80, 'TOMATOES': 80}
FAIR_EM = 10000
SOFT_LIMIT = 80
UNWIND_SZ = 30
EM_SIZE = 15
TOM_EMA_ALPHA = 0.03
TOM_Z_WINDOW = 25
TOM_Z_THRESH = 2.5
TOM_SIZE = 15
TOM_AGG_EDGE = 1

class Trader:

    def bid(self):
        return 15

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
        lim = LIMITS['EMERALDS']
        if not od.buy_orders or not od.sell_orders:
            return orders
        best_bid = max(od.buy_orders)
        best_ask = min(od.sell_orders)
        for ask, qty in sorted(od.sell_orders.items()):
            if ask < FAIR_EM:
                cap = lim - pos
                if cap <= 0:
                    break
                f = min(-qty, cap)
                orders.append(Order('EMERALDS', ask, f))
                pos += f
        for bid, qty in sorted(od.buy_orders.items(), reverse=True):
            if bid > FAIR_EM:
                cap = lim + pos
                if cap <= 0:
                    break
                f = min(qty, cap)
                orders.append(Order('EMERALDS', bid, -f))
                pos -= f
        if pos > SOFT_LIMIT + 10:
            orders.append(Order('EMERALDS', best_bid, -min(UNWIND_SZ, pos + lim)))
            return orders
        if pos < -(SOFT_LIMIT + 10):
            orders.append(Order('EMERALDS', best_ask, min(UNWIND_SZ, lim - pos)))
            return orders
        our_bid = min(best_bid + 1, FAIR_EM - 1)
        our_ask = max(best_ask - 1, FAIR_EM + 1)
        bc = SOFT_LIMIT - pos
        sc = SOFT_LIMIT + pos
        if bc > 0:
            orders.append(Order('EMERALDS', our_bid, min(EM_SIZE, bc)))
        if sc > 0:
            orders.append(Order('EMERALDS', our_ask, -min(EM_SIZE, sc)))
        return orders

    def trade_tomatoes(self, od: OrderDepth, pos: int, ts: dict):
        orders = []
        lim = LIMITS['TOMATOES']
        if not od.buy_orders or not od.sell_orders:
            return (orders, ts)
        best_bid = max(od.buy_orders)
        best_ask = min(od.sell_orders)
        mid = (best_bid + best_ask) / 2
        ema = ts.get('e', mid)
        ema = TOM_EMA_ALPHA * mid + (1 - TOM_EMA_ALPHA) * ema
        ts['e'] = ema
        fair = ema
        hist = ts.get('h', [])
        hist.append(mid)
        if len(hist) > TOM_Z_WINDOW:
            hist = hist[-TOM_Z_WINDOW:]
        ts['h'] = hist
        z = (mid - np.mean(hist)) / np.std(hist) if len(hist) >= 5 and np.std(hist) > 0 else 0.0
        if pos > SOFT_LIMIT + 10:
            orders.append(Order('TOMATOES', best_bid, -min(UNWIND_SZ, pos + lim)))
            return (orders, ts)
        if pos < -(SOFT_LIMIT + 10):
            orders.append(Order('TOMATOES', best_ask, min(UNWIND_SZ, lim - pos)))
            return (orders, ts)
        spread = 2
        if z > TOM_Z_THRESH:
            buy_spread, sell_spread = (spread + 1, spread - 1)
        elif z < -TOM_Z_THRESH:
            buy_spread, sell_spread = (spread - 1, spread + 1)
        else:
            buy_spread, sell_spread = (spread, spread)
        inv_skew = -round(pos / SOFT_LIMIT * spread)
        inv_skew = max(-spread, min(spread, inv_skew))
        buy_p = round(fair) - buy_spread + inv_skew
        sell_p = round(fair) + sell_spread + inv_skew
        bc = SOFT_LIMIT - pos
        sc = SOFT_LIMIT + pos
        for ask, qty in sorted(od.sell_orders.items()):
            if ask < fair - TOM_AGG_EDGE:
                cap = min(bc, lim - pos)
                if cap <= 0:
                    break
                f = min(-qty, cap)
                orders.append(Order('TOMATOES', ask, f))
                pos += f
                bc -= f
        for bid, qty in sorted(od.buy_orders.items(), reverse=True):
            if bid > fair + TOM_AGG_EDGE:
                cap = min(sc, lim + pos)
                if cap <= 0:
                    break
                f = min(qty, cap)
                orders.append(Order('TOMATOES', bid, -f))
                pos -= f
                sc -= f
        if bc > 0:
            orders.append(Order('TOMATOES', buy_p, min(TOM_SIZE, bc)))
        if sc > 0:
            orders.append(Order('TOMATOES', sell_p, -min(TOM_SIZE, sc)))
        return (orders, ts)