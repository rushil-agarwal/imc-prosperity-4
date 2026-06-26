from datamodel import Order, OrderDepth, TradingState
import json
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200}
V_LIMIT = 300

def best(od: OrderDepth):
    if not od.buy_orders or not od.sell_orders:
        return (None, None, None, None)
    bb = max(od.buy_orders)
    ba = min(od.sell_orders)
    bid_vol = od.buy_orders[bb]
    ask_vol = -od.sell_orders[ba]
    return (bb, ba, bid_vol, ask_vol)

class Trader:

    def _load(self, raw):
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except:
            return {}

    def _save(self, data):
        return json.dumps(data)

    def _ema(self, data, key, val, alpha):
        prev = data.get(key, val)
        new = (1 - alpha) * prev + alpha * val
        data[key] = new
        return new

    def trade_hp(self, od, pos, data):
        orders = []
        bb, ba, _, _ = best(od)
        if bb is None:
            return orders
        mid = (bb + ba) / 2
        fair = self._ema(data, 'hp_fair', mid, 0.02)
        spread = ba - bb
        deviation = mid - fair
        limit = LIMITS['HYDROGEL_PACK']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        threshold = max(8, spread * 0.5)
        size = max(1, min(60, 20 + abs(pos) // 2))
        if deviation > threshold and sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', int(bb), -min(size, sell_cap)))
        elif deviation < -threshold and buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', int(ba), min(size, buy_cap)))
        return orders

    def trade_ve(self, od, pos):
        orders = []
        bb, ba, bv, av = best(od)
        if bb is None:
            return orders
        mid = (bb + ba) / 2
        den = bv + av
        if den > 0:
            micro = (bb * av + ba * bv) / den
            imbalance = (bv - av) / den
        else:
            micro = mid
            imbalance = 0
        fair = 0.7 * micro + 0.3 * mid
        limit = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        edge = 1.5
        if ba < fair - edge and buy_cap > 0:
            qty = max(1, min(60, buy_cap))
            orders.append(Order('VELVETFRUIT_EXTRACT', int(ba), qty))
        if bb > fair + edge and sell_cap > 0:
            qty = max(1, min(60, sell_cap))
            orders.append(Order('VELVETFRUIT_EXTRACT', int(bb), -qty))
        base_size = 40
        size = max(1, min(limit, base_size + abs(pos) // 4))
        bid_px = int(bb + 1)
        ask_px = int(ba - 1)
        inv_skew = int(pos / 50)
        flow_skew = int(imbalance * 2)
        bid_px = int(bid_px - inv_skew + flow_skew)
        ask_px = int(ask_px - inv_skew + flow_skew)
        if bid_px >= ask_px:
            bid_px = int(bb)
            ask_px = int(ba)
        if buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', bid_px, min(size, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', ask_px, -min(size, sell_cap)))
        return orders

    def trade_vev(self, state):
        result = {}
        strikes = []
        mids = {}
        books = {}
        for p, od in state.order_depths.items():
            if not p.startswith('VEV_'):
                continue
            bb, ba, _, _ = best(od)
            if bb is None:
                continue
            K = int(p.split('_')[1])
            mid = (bb + ba) / 2
            strikes.append(K)
            mids[K] = mid
            books[K] = (p, bb, ba)
        strikes.sort()
        for i in range(1, len(strikes) - 1):
            K1, K2, K3 = (strikes[i - 1], strikes[i], strikes[i + 1])
            if K1 not in mids or K3 not in mids:
                continue
            p2, bb2, ba2 = books[K2]
            pos = state.position.get(p2, 0)
            fair = (mids[K1] + mids[K3]) / 2
            resid = mids[K2] - fair
            buy_cap = max(0, V_LIMIT - pos)
            sell_cap = max(0, V_LIMIT + pos)
            if not 5000 <= K2 <= 5500:
                continue
            size = max(1, min(120, int(40 + abs(resid) * 15)))
            if resid > 2 and sell_cap > 0:
                result.setdefault(p2, []).append(Order(p2, int(bb2), -min(size, sell_cap)))
            elif resid < -2 and buy_cap > 0:
                result.setdefault(p2, []).append(Order(p2, int(ba2), min(size, buy_cap)))
        return result

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result = {}
        if 'VELVETFRUIT_EXTRACT' in state.order_depths:
            orders = self.trade_ve(state.order_depths['VELVETFRUIT_EXTRACT'], state.position.get('VELVETFRUIT_EXTRACT', 0))
            if orders:
                result['VELVETFRUIT_EXTRACT'] = orders
        return (result, 0, self._save(data))