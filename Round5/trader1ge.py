from typing import Dict, List
from datamodel import Order, TradingState, Symbol

class Trader:

    def __init__(self):
        self.limit = 10
        self.obi_threshold = 0.8

    def run(self, state: TradingState) -> tuple[Dict[Symbol, List[Order]], int, str]:
        result = {}
        for product, depth in state.order_depths.items():
            if not depth.buy_orders or not depth.sell_orders:
                continue
            best_bid = max(depth.buy_orders.keys())
            best_ask = min(depth.sell_orders.keys())
            bid_vol = sum(depth.buy_orders.values())
            ask_vol = sum((abs(v) for v in depth.sell_orders.values()))
            total_vol = bid_vol + ask_vol
            if total_vol == 0:
                continue
            obi = (bid_vol - ask_vol) / total_vol
            mid_price = (best_bid + best_ask) / 2.0
            spread = best_ask - best_bid
            pos = state.position.get(product, 0)
            b_vol = self.limit - pos
            a_vol = -self.limit - pos
            orders = []
            if obi > self.obi_threshold and b_vol > 0:
                take_qty = min(b_vol, abs(depth.sell_orders.get(best_ask, 0)))
                if take_qty > 0:
                    orders.append(Order(product, best_ask, take_qty))
                    b_vol -= take_qty
                    pos += take_qty
            elif obi < -self.obi_threshold and a_vol < 0:
                take_qty = min(abs(a_vol), depth.buy_orders.get(best_bid, 0))
                if take_qty > 0:
                    orders.append(Order(product, best_bid, -take_qty))
                    a_vol += take_qty
                    pos -= take_qty
            skew = pos / self.limit * 2.0
            spread_edge = spread * 0.4
            micro_price = mid_price + obi * spread * 0.5
            our_bid = int(round(micro_price - spread_edge - skew))
            our_ask = int(round(micro_price + spread_edge - skew))
            our_bid = min(our_bid, best_ask - 1)
            our_ask = max(our_ask, best_bid + 1)
            if our_bid >= our_ask:
                our_bid = our_ask - 1
            if b_vol > 0:
                orders.append(Order(product, our_bid, b_vol))
            if a_vol < 0:
                orders.append(Order(product, our_ask, a_vol))
            result[product] = orders
        return (result, 0, '')