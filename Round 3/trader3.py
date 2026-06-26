from datamodel import Order, OrderDepth, TradingState
import json
import math
LIMITS = {'VELVETFRUIT_EXTRACT': 200, 'VEV_4000': 300, 'VEV_4500': 300, 'VEV_5000': 300, 'VEV_5100': 300, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300, 'VEV_6000': 300, 'VEV_6500': 300}
LIQUID_STRIKES = {5000, 5100, 5200, 5300, 5400, 5500}

def best(od: OrderDepth):
    if not od.buy_orders or not od.sell_orders:
        return (None, None, None, None)
    bb = max(od.buy_orders)
    ba = min(od.sell_orders)
    if bb <= 0 or ba <= 0:
        return (None, None, None, None)
    bid_vol = od.buy_orders[bb]
    ask_vol = -od.sell_orders[ba]
    return (bb, ba, bid_vol, ask_vol)

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def call_delta(S, K):
    return 1.0 / (1.0 + math.exp((K - S) / 120.0))

class Trader:

    def _load(self, raw):
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _save(self, data):
        try:
            return json.dumps(data)
        except Exception:
            return '{}'

    def _ema(self, data, key, val, alpha):
        prev = data.get(key, val)
        new = (1.0 - alpha) * prev + alpha * val
        data[key] = new
        return new

    def _trade_ve_mm(self, od, pos, data):
        orders = []
        bb, ba, bv, av = best(od)
        if bb is None:
            return orders
        mid = (bb + ba) / 2.0
        den = bv + av
        if den > 0:
            micro = (bb * av + ba * bv) / den
            imbalance = (bv - av) / den
        else:
            micro = mid
            imbalance = 0.0
        ema = self._ema(data, 've_ema', mid, 0.04)
        prev_mid = data.get('ve_prev_mid', mid)
        data['ve_prev_mid'] = mid
        vol = data.get('ve_vol', abs(mid - prev_mid))
        vol = 0.9 * vol + 0.1 * abs(mid - prev_mid)
        data['ve_vol'] = vol
        fair = 0.6 * micro + 0.25 * mid + 0.15 * ema - 0.12 * (mid - prev_mid)
        limit = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = max(0, limit - pos)
        sell_cap = max(0, limit + pos)
        spread = max(1, ba - bb)
        take_edge = max(1.0, 0.22 * spread, 0.75 * vol)
        if ba <= fair - take_edge and buy_cap > 0:
            qty = min(buy_cap, max(1, int(18 + (fair - ba) * 6)))
            orders.append(Order('VELVETFRUIT_EXTRACT', int(ba), qty))
        if bb >= fair + take_edge and sell_cap > 0:
            qty = min(sell_cap, max(1, int(18 + (bb - fair) * 6)))
            orders.append(Order('VELVETFRUIT_EXTRACT', int(bb), -qty))
        width = max(1, int(round(max(0.35 * spread, 0.8 * vol))))
        pos_bias = int(pos / 45)
        flow_bias = int(round(imbalance * 2))
        bid_px = int(round(fair - width - pos_bias + flow_bias))
        ask_px = int(round(fair + width - pos_bias + flow_bias))
        if bid_px >= ask_px:
            bid_px = int(bb)
            ask_px = int(ba)
        quote_size = int(clamp(25 + abs(pos) // 6, 8, 40))
        if buy_cap > 0 and bid_px > 0 and (bid_px < ask_px):
            orders.append(Order('VELVETFRUIT_EXTRACT', bid_px, min(quote_size, buy_cap)))
        if sell_cap > 0 and ask_px > 0 and (bid_px < ask_px):
            orders.append(Order('VELVETFRUIT_EXTRACT', ask_px, -min(quote_size, sell_cap)))
        return orders

    def _trade_vev_surface(self, state, data):
        orders = {}
        ve_od = state.order_depths.get('VELVETFRUIT_EXTRACT')
        if ve_od is None:
            return (orders, 0, False)
        pack = best(ve_od)
        if pack[0] is None:
            return (orders, 0, False)
        S = (pack[0] + pack[1]) / 2.0
        books = {}
        for p, od in state.order_depths.items():
            if not p.startswith('VEV_'):
                continue
            bb, ba, bvol, avol = best(od)
            if bb is None:
                continue
            K = int(p.split('_')[1])
            if K not in LIQUID_STRIKES:
                continue
            mid = (bb + ba) / 2.0
            books[K] = {'product': p, 'K': K, 'bb': bb, 'ba': ba, 'bvol': bvol, 'avol': avol, 'mid': mid, 'pos': state.position.get(p, 0), 'spread': max(1, ba - bb)}
        strikes = sorted(books.keys())
        if len(strikes) < 3:
            return (orders, 0, False)
        best_gap = 0.0
        best_triplet = None
        for i in range(1, len(strikes) - 1):
            k1 = strikes[i - 1]
            k2 = strikes[i]
            k3 = strikes[i + 1]
            c1 = books[k1]['mid']
            c2 = books[k2]['mid']
            c3 = books[k3]['mid']
            gap = c1 - 2.0 * c2 + c3
            avg_spread = (books[k1]['spread'] + books[k2]['spread'] + books[k3]['spread']) / 3.0
            threshold = max(0.9, 0.35 * avg_spread)
            if gap < -threshold and gap < best_gap:
                best_gap = gap
                best_triplet = (k1, k2, k3, threshold)
        expected_pos = {K: books[K]['pos'] for K in books}
        if best_triplet is not None:
            k1, k2, k3, threshold = best_triplet
            a1 = books[k1]
            a2 = books[k2]
            a3 = books[k3]
            max_q = 10 + int(min(50.0, abs(best_gap) * 4.0))
            q = min(max_q, a1['avol'], a3['avol'], a2['bvol'] // 2, max(0, LIMITS[a1['product']] - a1['pos']), max(0, LIMITS[a3['product']] - a3['pos']), max(0, LIMITS[a2['product']] + a2['pos']) // 2)
            if q > 0:
                orders.setdefault(a1['product'], []).append(Order(a1['product'], int(a1['ba']), q))
                orders.setdefault(a2['product'], []).append(Order(a2['product'], int(a2['bb']), -2 * q))
                orders.setdefault(a3['product'], []).append(Order(a3['product'], int(a3['ba']), q))
                expected_pos[k1] += q
                expected_pos[k2] -= 2 * q
                expected_pos[k3] += q
        net_delta = 0.0
        for K in strikes:
            pos_after = expected_pos[K]
            net_delta += pos_after * call_delta(S, K)
        target_ve_pos = int(round(-net_delta))
        target_ve_pos = clamp(target_ve_pos, -LIMITS['VELVETFRUIT_EXTRACT'], LIMITS['VELVETFRUIT_EXTRACT'])
        current_ve_pos = state.position.get('VELVETFRUIT_EXTRACT', 0)
        hedge_diff = int(target_ve_pos - current_ve_pos)
        any_trade = best_triplet is not None
        return (orders, hedge_diff, any_trade)

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result = {}
        vev_orders, hedge_diff, any_vev_trade = self._trade_vev_surface(state, data)
        for product, os in vev_orders.items():
            if os:
                result.setdefault(product, []).extend(os)
        ve_od = state.order_depths.get('VELVETFRUIT_EXTRACT')
        if ve_od is not None:
            bb, ba, _, _ = best(ve_od)
            if bb is not None:
                ve_pos = state.position.get('VELVETFRUIT_EXTRACT', 0)
                if any_vev_trade or abs(hedge_diff) >= 5:
                    if hedge_diff > 0:
                        q = min(hedge_diff, LIMITS['VELVETFRUIT_EXTRACT'] - ve_pos)
                        if q > 0:
                            result.setdefault('VELVETFRUIT_EXTRACT', []).append(Order('VELVETFRUIT_EXTRACT', int(ba), q))
                    elif hedge_diff < 0:
                        q = min(-hedge_diff, LIMITS['VELVETFRUIT_EXTRACT'] + ve_pos)
                        if q > 0:
                            result.setdefault('VELVETFRUIT_EXTRACT', []).append(Order('VELVETFRUIT_EXTRACT', int(bb), -q))
                else:
                    ve_orders = self._trade_ve_mm(ve_od, ve_pos, data)
                    if ve_orders:
                        result.setdefault('VELVETFRUIT_EXTRACT', []).extend(ve_orders)
        return (result, 0, self._save(data))