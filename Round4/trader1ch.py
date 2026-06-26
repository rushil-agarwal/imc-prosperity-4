from datamodel import Order, OrderDepth, TradingState
import json
LIMIT = 200
LEVELS = [5, 6, 7, 8, 9]
BASE_QTY = 120

class Trader:

    def run(self, state: TradingState):
        data = {}
        if state.traderData:
            try:
                data = json.loads(state.traderData)
            except:
                data = {}
        stats = data.get('stats', {})
        if not isinstance(stats, dict):
            stats = {}
        result = {}
        od = state.order_depths.get('HYDROGEL_PACK')
        if not od or not od.buy_orders or (not od.sell_orders):
            return (result, 0, json.dumps(data))
        bb = max(od.buy_orders)
        ba = min(od.sell_orders)
        mid = (bb + ba) / 2
        pos = state.position.get('HYDROGEL_PACK', 0)
        buy_cap = LIMIT - pos
        sell_cap = LIMIT + pos
        best_d = None
        best_score = -1000000000.0
        for d in LEVELS:
            s = stats.get(str(d), {'pnl': 0, 'fills': 1})
            score = s['pnl'] / s['fills']
            if score > best_score:
                best_score = score
                best_d = d
        if best_d is None:
            best_d = 7
        orders = []
        bid_vol = abs(od.buy_orders[bb])
        ask_vol = abs(od.sell_orders[ba])
        if bid_vol > ask_vol:
            if buy_cap > 0:
                price = int(round(mid - best_d))
                orders.append(Order('HYDROGEL_PACK', price, min(BASE_QTY, buy_cap)))
        elif sell_cap > 0:
            price = int(round(mid + best_d))
            orders.append(Order('HYDROGEL_PACK', price, -min(BASE_QTY, sell_cap)))
        if pos > 0:
            orders.append(Order('HYDROGEL_PACK', ba - 1, -pos))
        elif pos < 0:
            orders.append(Order('HYDROGEL_PACK', bb + 1, -pos))
        result['HYDROGEL_PACK'] = orders
        data['stats'] = stats
        return (result, 0, json.dumps(data))