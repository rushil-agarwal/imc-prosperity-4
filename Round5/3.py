import json
from datamodel import OrderDepth, TradingState, Order
from typing import Dict, List
TARGET_POSITIONS = {'PEBBLES_XL': 10, 'OXYGEN_SHAKE_GARLIC': 10, 'MICROCHIP_SQUARE': 10, 'GALAXY_SOUNDS_BLACK_HOLES': 10, 'PANEL_2X4': 10, 'SLEEP_POD_POLYESTER': 10, 'SLEEP_POD_SUEDE': 10, 'UV_VISOR_RED': 10, 'ROBOT_MOPPING': 10, 'TRANSLATOR_VOID_BLUE': 10, 'UV_VISOR_MAGENTA': 10, 'SLEEP_POD_COTTON': 10, 'ROBOT_DISHES': 10, 'SNACKPACK_STRAWBERRY': 10, 'GALAXY_SOUNDS_SOLAR_FLAMES': 10, 'SLEEP_POD_LAMB_WOOL': 10, 'SLEEP_POD_NYLON': 10, 'OXYGEN_SHAKE_CHOCOLATE': 10, 'PEBBLES_M': 10, 'MICROCHIP_CIRCLE': 10, 'SNACKPACK_VANILLA': 10, 'SNACKPACK_RASPBERRY': 10, 'GALAXY_SOUNDS_DARK_MATTER': 10, 'GALAXY_SOUNDS_SOLAR_WINDS': 10, 'OXYGEN_SHAKE_MINT': 10, 'UV_VISOR_YELLOW': 10, 'MICROCHIP_OVAL': -10, 'PEBBLES_XS': -10, 'UV_VISOR_AMBER': -10, 'ROBOT_IRONING': -10, 'MICROCHIP_TRIANGLE': -10, 'PEBBLES_S': -10, 'ROBOT_VACUUMING': -10, 'TRANSLATOR_SPACE_GRAY': -10, 'MICROCHIP_RECTANGLE': -10, 'TRANSLATOR_ASTRO_BLACK': -10, 'PANEL_4X4': -10, 'PEBBLES_L': -10, 'SNACKPACK_PISTACHIO': -10, 'PANEL_1X4': -10, 'ROBOT_LAUNDRY': -10, 'UV_VISOR_ORANGE': -10, 'PANEL_2X2': -10, 'OXYGEN_SHAKE_EVENING_BREATH': -10, 'OXYGEN_SHAKE_MORNING_BREATH': -10, 'GALAXY_SOUNDS_PLANETARY_RINGS': -10, 'SNACKPACK_CHOCOLATE': -10, 'PANEL_1X2': -10, 'TRANSLATOR_ECLIPSE_CHARCOAL': -10, 'TRANSLATOR_GRAPHITE_MIST': -10}
POS_LIMIT = 10
MEAN_REVERSION_PRODUCTS = {'UV_VISOR_YELLOW', 'OXYGEN_SHAKE_MINT', 'GALAXY_SOUNDS_DARK_MATTER', 'GALAXY_SOUNDS_SOLAR_WINDS', 'SNACKPACK_RASPBERRY', 'SNACKPACK_VANILLA'}
MR_WINDOW = 300
MR_ENTRY_Z = 1.8
MR_EXIT_Z = 0.2

class Trader:

    def run(self, state: TradingState):
        result: Dict[str, List[Order]] = {}
        try:
            pstate = json.loads(state.traderData) if state.traderData else {}
        except Exception:
            pstate = {}
        price_history = pstate.get('ph', {})
        for product, order_depth in state.order_depths.items():
            if product not in TARGET_POSITIONS:
                continue
            orders: List[Order] = []
            target = TARGET_POSITIONS[product]
            best_bid = max(order_depth.buy_orders.keys()) if order_depth.buy_orders else None
            best_ask = min(order_depth.sell_orders.keys()) if order_depth.sell_orders else None
            if best_bid is None or best_ask is None:
                continue
            mid = (best_bid + best_ask) / 2
            cur_pos = state.position.get(product, 0)
            hist = price_history.get(product, [])
            hist.append(mid)
            if len(hist) > MR_WINDOW + 10:
                hist = hist[-(MR_WINDOW + 10):]
            price_history[product] = hist
            gap = target - cur_pos
            if gap != 0:
                if gap > 0:
                    price = best_ask
                    qty = min(gap, POS_LIMIT - cur_pos)
                    if qty > 0 and price in order_depth.sell_orders:
                        vol = min(qty, abs(order_depth.sell_orders[price]))
                        if vol > 0:
                            orders.append(Order(product, price, vol))
                        remaining = qty - vol
                        if remaining > 0:
                            orders.append(Order(product, best_ask - 1, remaining))
                    elif qty > 0:
                        orders.append(Order(product, best_ask, qty))
                else:
                    price = best_bid
                    qty = min(-gap, cur_pos - -POS_LIMIT)
                    if qty > 0 and price in order_depth.buy_orders:
                        vol = min(qty, abs(order_depth.buy_orders[price]))
                        if vol > 0:
                            orders.append(Order(product, price, -vol))
                        remaining = qty - vol
                        if remaining > 0:
                            orders.append(Order(product, best_bid + 1, -remaining))
                    elif qty > 0:
                        orders.append(Order(product, best_bid, -qty))
            if gap == 0 and product in MEAN_REVERSION_PRODUCTS and (len(hist) >= MR_WINDOW):
                import numpy as np
                window = hist[-MR_WINDOW:]
                mean_p = sum(window) / len(window)
                std_p = (sum(((x - mean_p) ** 2 for x in window)) / len(window)) ** 0.5
                if std_p > 0.5:
                    z = (mid - mean_p) / std_p
                    pass
            if orders:
                result[product] = orders
        compact_ph = {p: v[-MR_WINDOW:] for p, v in price_history.items()}
        new_state = json.dumps({'ph': compact_ph})
        if len(new_state) > 45000:
            keys = list(compact_ph.keys())[:20]
            new_state = json.dumps({'ph': {k: compact_ph[k][-100:] for k in keys}})
        return (result, 0, new_state)