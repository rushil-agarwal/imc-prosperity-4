from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
import numpy as np
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
ASH_FAIR = 10000
ASH_UNWIND = 30
ASH_MM_SIZE = 20
PEPPER_HISTORY = 50
PEPPER_TREND_HORIZON = 60
PEPPER_AGG_SIZE = 25
PEPPER_MM_SIZE = 15

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def rolling_slope(values):
    if len(values) < 6:
        return 0.0
    y = np.array(values[-30:], dtype=float)
    x = np.arange(len(y), dtype=float)
    x = x - x.mean()
    y = y - y.mean()
    denom = float(np.sum(x * x))
    if denom <= 0:
        return 0.0
    return float(np.sum(x * y) / denom)

class Trader:

    def _load_state(self, traderData: str):
        if not traderData:
            return {'ash_mid_hist': [], 'pepper_mid_hist': []}
        try:
            data = json.loads(traderData)
            if 'ash_mid_hist' not in data:
                data['ash_mid_hist'] = []
            if 'pepper_mid_hist' not in data:
                data['pepper_mid_hist'] = []
            return data
        except Exception:
            return {'ash_mid_hist': [], 'pepper_mid_hist': []}

    def _best_prices(self, od: OrderDepth):
        if not od.buy_orders or not od.sell_orders:
            return (None, None, None)
        best_bid = max(od.buy_orders.keys())
        best_ask = min(od.sell_orders.keys())
        if best_bid <= 0 or best_ask <= 0:
            return (None, None, None)
        mid = (best_bid + best_ask) / 2.0
        return (best_bid, best_ask, mid)

    def _trade_ash(self, od: OrderDepth, pos: int):
        orders = []
        best_bid, best_ask, mid = self._best_prices(od)
        if best_bid is None:
            return orders
        limit = LIMITS['ASH_COATED_OSMIUM']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        for ask, qty in sorted(od.sell_orders.items()):
            if ask <= ASH_FAIR - 1 and buy_cap > 0:
                qty_to_buy = min(-qty, buy_cap)
                if qty_to_buy > 0:
                    orders.append(Order('ASH_COATED_OSMIUM', ask, qty_to_buy))
                    pos += qty_to_buy
                    buy_cap -= qty_to_buy
        for bid, qty in sorted(od.buy_orders.items(), reverse=True):
            if bid >= ASH_FAIR + 1 and sell_cap > 0:
                qty_to_sell = min(qty, sell_cap)
                if qty_to_sell > 0:
                    orders.append(Order('ASH_COATED_OSMIUM', bid, -qty_to_sell))
                    pos -= qty_to_sell
                    sell_cap -= qty_to_sell
        if pos > 40 and sell_cap > 0:
            unwind = min(ASH_UNWIND, pos - 20, sell_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', best_bid, -unwind))
                pos -= unwind
                sell_cap -= unwind
        if pos < -40 and buy_cap > 0:
            unwind = min(ASH_UNWIND, -20 - pos, buy_cap)
            if unwind > 0:
                orders.append(Order('ASH_COATED_OSMIUM', best_ask, unwind))
                pos += unwind
                buy_cap -= unwind
        if buy_cap > 0 and best_bid < ASH_FAIR:
            bid_px = min(best_bid + 1, ASH_FAIR - 1)
            qty = min(ASH_MM_SIZE, buy_cap)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', bid_px, qty))
        if sell_cap > 0 and best_ask > ASH_FAIR:
            ask_px = max(best_ask - 1, ASH_FAIR + 1)
            qty = min(ASH_MM_SIZE, sell_cap)
            if qty > 0:
                orders.append(Order('ASH_COATED_OSMIUM', ask_px, -qty))
        return orders

    def _trade_pepper(self, od: OrderDepth, pos: int, hist: list, timestamp: int):
        orders = []
        best_bid, best_ask, mid = self._best_prices(od)
        if best_bid is None:
            return (orders, hist)
        limit = LIMITS['INTARIAN_PEPPER_ROOT']
        hist = list(hist)
        hist.append(mid)
        if len(hist) > PEPPER_HISTORY:
            hist = hist[-PEPPER_HISTORY:]
        slope = rolling_slope(hist)
        fair = mid + slope * PEPPER_TREND_HORIZON
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        if len(hist) < 8:
            target_pos = 30
        elif slope > 0.02:
            target_pos = 80
        elif slope < -0.02:
            target_pos = -20
        else:
            target_pos = 10
        if pos < target_pos and buy_cap > 0:
            needed = min(target_pos - pos, buy_cap)
            if best_ask <= fair + 1:
                qty = min(needed, PEPPER_AGG_SIZE)
                if qty > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', best_ask, qty))
                    pos += qty
                    buy_cap -= qty
                    needed -= qty
            if needed > 0 and buy_cap > 0:
                bid_px = min(best_bid + 1, int(round(fair)) - 1)
                bid_px = max(1, bid_px)
                qty = min(needed, PEPPER_MM_SIZE)
                if qty > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', bid_px, qty))
                    pos += qty
                    buy_cap -= qty
        if pos > target_pos and sell_cap > 0:
            excess = min(pos - target_pos, sell_cap)
            if best_bid >= fair - 1:
                qty = min(excess, PEPPER_AGG_SIZE)
                if qty > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', best_bid, -qty))
                    pos -= qty
                    sell_cap -= qty
                    excess -= qty
            if excess > 0 and sell_cap > 0:
                ask_px = max(best_ask - 1, int(round(fair)) + 1)
                ask_px = max(1, ask_px)
                qty = min(excess, PEPPER_MM_SIZE)
                if qty > 0:
                    orders.append(Order('INTARIAN_PEPPER_ROOT', ask_px, -qty))
                    pos -= qty
                    sell_cap -= qty
        return (orders, hist)

    def run(self, state: TradingState):
        data = self._load_state(state.traderData)
        result: Dict[str, List[Order]] = {}
        for product, od in state.order_depths.items():
            pos = state.position.get(product, 0)
            if product == 'ASH_COATED_OSMIUM':
                orders = self._trade_ash(od, pos)
                if orders:
                    result[product] = orders
            elif product == 'INTARIAN_PEPPER_ROOT':
                orders, hist = self._trade_pepper(od, pos, data.get('pepper_mid_hist', []), state.timestamp)
                data['pepper_mid_hist'] = hist
                if orders:
                    result[product] = orders
        return (result, 0, json.dumps(data))