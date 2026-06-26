import math
from typing import Dict, List
from datamodel import Order, TradingState, Symbol

class Trader:

    def __init__(self):
        self.limit = 10
        self.obi_threshold = 0.75
        self.skew_aggressiveness = 2.5

    def run(self, state: TradingState) -> tuple[Dict[Symbol, List[Order]], int, str]:
        result = {}
        for product, depth in state.order_depths.items():
            if not depth.buy_orders or not depth.sell_orders:
                continue
            best_bid = max(depth.buy_orders.keys())
            best_ask = min(depth.sell_orders.keys())
            spread = best_ask - best_bid
            bid_vol = sum(depth.buy_orders.values())
            ask_vol = sum((abs(v) for v in depth.sell_orders.values()))
            total_vol = bid_vol + ask_vol
            if total_vol == 0:
                continue
            obi = (bid_vol - ask_vol) / total_vol
            mid_price = (best_bid + best_ask) / 2.0
            pos = state.position.get(product, 0)
            b_vol = self.limit - pos
            a_vol = -self.limit - pos
            orders = []
            if obi > self.obi_threshold and b_vol > 0:
                for ask_price, ask_qty in list(depth.sell_orders.items()):
                    if ask_price <= best_ask + 1 and b_vol > 0:
                        take_qty = min(b_vol, abs(ask_qty))
                        orders.append(Order(product, ask_price, take_qty))
                        b_vol -= take_qty
                        pos += take_qty
            elif obi < -self.obi_threshold and a_vol < 0:
                for bid_price, bid_qty in list(depth.buy_orders.items()):
                    if bid_price >= best_bid - 1 and a_vol < 0:
                        take_qty = min(abs(a_vol), bid_qty)
                        orders.append(Order(product, bid_price, -take_qty))
                        a_vol += take_qty
                        pos -= take_qty
            micro_price = mid_price + obi * spread * 0.5
            skew = pos / self.limit * self.skew_aggressiveness
            if spread > 2:
                edge = math.ceil(spread / 2.0) - 1
            else:
                edge = spread / 2.0
            our_bid = int(round(micro_price - edge - skew))
            our_ask = int(round(micro_price + edge - skew))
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