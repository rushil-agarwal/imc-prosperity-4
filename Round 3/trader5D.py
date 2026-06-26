from datamodel import Order, OrderDepth, TradingState
LIMIT_VE = 200
LIMIT_VEV = 300
BASE_SIZE = 80

def best(od: OrderDepth):
    if od is None:
        return (None, None)
    if not od.buy_orders or not od.sell_orders:
        return (None, None)
    return (max(od.buy_orders), min(od.sell_orders))

def clamp(x, lo, hi):
    return max(lo, min(hi, x))
SCHEDULE = {'VELVETFRUIT_EXTRACT': {5900: -200, 59200: 200, 84700: -200}, 'VEV_5000': {17400: -300, 59200: 300, 84700: -300}, 'VEV_5100': {5500: -300, 59200: 300, 84700: -300}, 'VEV_5200': {5500: -300, 59200: 300, 84700: -300}}

class Trader:

    def get_schedule_target(self, product, t):
        if product not in SCHEDULE:
            return 0
        target = 0
        for ts in SCHEDULE[product]:
            if t >= ts:
                target = SCHEDULE[product][ts]
        return target

    def run(self, state: TradingState):
        result = {}
        t = state.timestamp
        ve_od = state.order_depths.get('VELVETFRUIT_EXTRACT')
        bb_ve, ba_ve = best(ve_od)
        if bb_ve is None or ba_ve is None:
            return (result, 0, '')
        S = (bb_ve + ba_ve) / 2
        for product, od in state.order_depths.items():
            bb, ba = best(od)
            if bb is None or ba is None:
                continue
            pos = state.position.get(product, 0)
            target = self.get_schedule_target(product, t)
            edge_ok = True
            if product.startswith('VEV_'):
                parts = product.split('_')
                if len(parts) != 2:
                    continue
                try:
                    K = int(parts[1])
                except:
                    continue
                intrinsic = max(0.0, S - K)
                mid = (bb + ba) / 2
                time_value = max(0.0, mid - intrinsic)
                if S <= 0:
                    edge_ok = False
                else:
                    iv_proxy = time_value / S
                    if iv_proxy < 1e-05:
                        edge_ok = False
            if not edge_ok:
                continue
            diff = target - pos
            if abs(diff) < 5:
                continue
            size = int(clamp(abs(diff), 10, BASE_SIZE))
            if diff > 0:
                result.setdefault(product, []).append(Order(product, int(ba), size))
            else:
                result.setdefault(product, []).append(Order(product, int(bb), -size))
        return (result, 0, '')