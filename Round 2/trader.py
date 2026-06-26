from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}
FAIR = 10000

def best(od):
    if not od.buy_orders or not od.sell_orders:
        return (None, None, None, None)
    bb = max(od.buy_orders)
    ba = min(od.sell_orders)
    if bb <= 0 or ba <= 0:
        return (None, None, None, None)
    return (bb, ba, od.buy_orders[bb], -od.sell_orders[ba])

class Trader:

    def bid(self):
        return 500

    def _load(self, raw):
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except:
            return {}

    def _ash(self, od, pos):
        orders = []
        bb, ba, bid_vol, ask_vol = best(od)
        if bb is None:
            return orders
        imbalance = (bid_vol - ask_vol) / (bid_vol + ask_vol)
        lim = LIMITS['ASH_COATED_OSMIUM']
        bc = max(0, lim - pos)
        sc = max(0, lim + pos)
        skew = int(imbalance * 2)
        if imbalance > 0.2:
            bid_px = min(bb + 1 + skew, FAIR - 1)
            ask_px = max(ba + 2, FAIR + 1)
        elif imbalance < -0.2:
            bid_px = min(bb - 2, FAIR - 1)
            ask_px = max(ba - 1 + skew, FAIR + 1)
        else:
            bid_px = min(bb + 1, FAIR - 1)
            ask_px = max(ba - 1, FAIR + 1)
        if bc > 0:
            orders.append(Order('ASH_COATED_OSMIUM', int(bid_px), min(25, bc)))
        if sc > 0:
            orders.append(Order('ASH_COATED_OSMIUM', int(ask_px), -min(25, sc)))
        rem_bc = bc
        for apx in sorted(od.sell_orders.keys()):
            if rem_bc <= 0:
                break
            if apx <= FAIR - 2:
                t = min(-od.sell_orders[apx], 35, rem_bc)
                orders.append(Order('ASH_COATED_OSMIUM', apx, t))
                rem_bc -= t
        rem_sc = sc
        for bpx in sorted(od.buy_orders.keys(), reverse=True):
            if rem_sc <= 0:
                break
            if bpx >= FAIR + 2:
                t = min(od.buy_orders[bpx], 35, rem_sc)
                orders.append(Order('ASH_COATED_OSMIUM', bpx, -t))
                rem_sc -= t
        return orders

    def _pepper(self, od, pos, data, timestamp):
        orders = []
        bb = max(od.buy_orders) if od.buy_orders else None
        ba = min(od.sell_orders) if od.sell_orders else None
        if bb is None and ba is None:
            return orders
        mid = ((bb or ba) + (ba or bb)) / 2.0
        alpha = 0.05
        ema = data.get('pep_ema', mid)
        open_ = data.get('pep_open', mid)
        peak = data.get('pep_peak', mid)
        ema = alpha * mid + (1.0 - alpha) * ema
        if mid > peak:
            peak = mid
        data['pep_ema'] = ema
        data['pep_open'] = open_
        data['pep_peak'] = peak
        ticks = max(timestamp, 1)
        remaining = max(10000 - ticks, 1)
        slope = (mid - open_) / ticks
        edge = slope * remaining
        breakdown = mid < peak - 18 and mid < ema - 4
        lim = LIMITS['INTARIAN_PEPPER_ROOT']
        bc = max(0, lim - pos)
        sc = max(0, lim + pos)
        if breakdown and pos > 0:
            rem = pos
            for bpx in sorted(od.buy_orders.keys(), reverse=True):
                if rem <= 0:
                    break
                t = min(od.buy_orders[bpx], rem)
                orders.append(Order('INTARIAN_PEPPER_ROOT', bpx, -t))
                rem -= t
            return orders
        if ticks < 20:
            target = lim
        elif ticks < 100:
            target = max(50, int(min(edge / 15, 1.0) * lim))
        else:
            target = int(max(min(edge / 15, 1.0), -1.0) * lim)
        target = max(-lim, min(lim, target))
        delta = target - pos
        if delta > 0 and bc > 0:
            rem = min(delta, bc)
            for apx in sorted(od.sell_orders.keys()):
                if rem <= 0:
                    break
                t = min(-od.sell_orders[apx], rem)
                orders.append(Order('INTARIAN_PEPPER_ROOT', apx, t))
                rem -= t
        elif delta < 0 and sc > 0:
            rem = min(-delta, sc)
            for bpx in sorted(od.buy_orders.keys(), reverse=True):
                if rem <= 0:
                    break
                t = min(od.buy_orders[bpx], rem)
                orders.append(Order('INTARIAN_PEPPER_ROOT', bpx, -t))
                rem -= t
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result = {}
        for product, od in state.order_depths.items():
            pos = state.position.get(product, 0)
            if product == 'ASH_COATED_OSMIUM':
                orders = self._ash(od, pos)
            elif product == 'INTARIAN_PEPPER_ROOT':
                orders = self._pepper(od, pos, data, state.timestamp)
            else:
                continue
            if orders:
                result[product] = orders
        return (result, 0, json.dumps(data))