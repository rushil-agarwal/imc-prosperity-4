from datamodel import Order, OrderDepth, TradingState
from typing import List, Dict
import json, math
LIMITS = {'HYDROGEL_PACK': 200, 'VELVETFRUIT_EXTRACT': 200, 'VEV_5000': 300, 'VEV_5100': 300, 'VEV_5200': 300, 'VEV_5300': 300, 'VEV_5400': 300, 'VEV_5500': 300}
TICKS_PER_DAY = 1000000
TRADING_DAYS_PER_YEAR = 252
TTE_START_DAYS = 7
HP_EMA_ALPHA = 2.0 / 101
HP_FAIR = 10000
HP_SKEW_PER = 20
HP_MAX_SKEW = 8
HP_QTY = 100
HP_HALF_SPREAD = 3
VE_EMA_ALPHA = 2.0 / 201
VE_SKEW_PER = 30
VE_MAX_SKEW = 6
VE_QTY = 50
VE_BOT_QTY = 30
VEV_IV = {'VEV_5000': 0.2, 'VEV_5100': 0.2, 'VEV_5200': 0.2, 'VEV_5300': 0.2, 'VEV_5400': 0.18, 'VEV_5500': 0.18}
VEV_QTY = 20
VEV_BID_EDGE = 1.5
VEV_ASK_EDGE = 0.5
MARK01_STRIKES = {'VEV_5300', 'VEV_5400', 'VEV_5500'}
MARK01_ASK_EDGE = 1.0

def _bb(od: OrderDepth):
    return max(od.buy_orders) if od.buy_orders else None

def _ba(od: OrderDepth):
    return min(od.sell_orders) if od.sell_orders else None

def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / 1.4142135623730951))

def _bs_call(S: float, K: float, T: float, sigma: float) -> float:
    if T <= 0.0 or S <= 0.0 or sigma <= 0.0:
        return max(S - K, 0.0)
    sqT = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + 0.5 * sigma * sigma * T) / sqT
    return S * _ncdf(d1) - K * _ncdf(d1 - sqT)

def _bs_delta(S: float, K: float, T: float, sigma: float) -> float:
    if T <= 0.0:
        return 1.0 if S > K else 0.0
    if S <= 0.0 or sigma <= 0.0:
        return 1.0 if S > K else 0.5
    sqT = sigma * math.sqrt(T)
    d1 = (math.log(S / K) + 0.5 * sigma * sigma * T) / sqT
    return _ncdf(d1)

class Trader:

    def _load(self, raw: str) -> dict:
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def _calc_tte(self, state: TradingState, data: dict) -> float:
        prev_ts = data.get('prev_ts', -1)
        cur_ts = state.timestamp
        day = data.get('day', 1)
        if 0 <= cur_ts < prev_ts - TICKS_PER_DAY // 2:
            day += 1
        data['day'] = day
        data['prev_ts'] = cur_ts
        elapsed = (day - 1) * TICKS_PER_DAY + cur_ts
        tte_ticks = TTE_START_DAYS * TICKS_PER_DAY - elapsed
        T = max(tte_ticks, 1000) / (TRADING_DAYS_PER_YEAR * TICKS_PER_DAY)
        return T

    def _bot_signals(self, state: TradingState) -> dict:
        sig = {'mark67_buying_ve': False, 'mark49_selling_ve': False, 'mark01_active': False}
        mkt = getattr(state, 'market_trades', {}) or {}
        for product, trade_list in mkt.items():
            for t in trade_list:
                buyer = getattr(t, 'buyer', None)
                seller = getattr(t, 'seller', None)
                if product == 'VELVETFRUIT_EXTRACT':
                    if buyer == 'Mark 67':
                        sig['mark67_buying_ve'] = True
                    if seller == 'Mark 49':
                        sig['mark49_selling_ve'] = True
                if product in MARK01_STRIKES and buyer == 'Mark 01':
                    sig['mark01_active'] = True
        return sig

    def _hydrogel(self, od: OrderDepth, pos: int, data: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        ema = data.get('hp_ema', mid)
        ema = HP_EMA_ALPHA * mid + (1.0 - HP_EMA_ALPHA) * ema
        data['hp_ema'] = ema
        fair = min(ema, HP_FAIR) if ema < HP_FAIR + 80 else HP_FAIR
        lim = LIMITS['HYDROGEL_PACK']
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-HP_MAX_SKEW, min(HP_MAX_SKEW, -pos / HP_SKEW_PER)))
        our_bid = int(min(bb + HP_HALF_SPREAD + skew, fair))
        our_ask = int(max(ba - HP_HALF_SPREAD + skew, fair + 1))
        if our_bid >= our_ask:
            return orders
        if buy_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_bid, min(HP_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('HYDROGEL_PACK', our_ask, -min(HP_QTY, sell_cap)))
        return orders

    def _velvetfruit(self, od: OrderDepth, pos: int, data: dict, sig: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None:
            return orders
        mid = (bb + ba) / 2.0
        ema = data.get('ve_ema', mid)
        ema = VE_EMA_ALPHA * mid + (1.0 - VE_EMA_ALPHA) * ema
        data['ve_ema'] = ema
        lim = LIMITS['VELVETFRUIT_EXTRACT']
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-VE_MAX_SKEW, min(VE_MAX_SKEW, -pos / VE_SKEW_PER)))
        our_bid = int(min(bb + 1 + skew, ema))
        our_ask = int(max(ba - 1 + skew, ema + 1))
        if our_bid >= ba or our_ask <= bb or our_bid >= our_ask:
            our_bid = int(ema) - 2
            our_ask = int(ema) + 2
        if buy_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_bid, min(VE_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order('VELVETFRUIT_EXTRACT', our_ask, -min(VE_QTY, sell_cap)))
        if sig['mark67_buying_ve'] and sell_cap > VE_QTY:
            extra = min(VE_BOT_QTY, sell_cap - VE_QTY)
            if extra > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', bb, -extra))
        if sig['mark49_selling_ve'] and buy_cap > VE_QTY:
            extra = min(VE_BOT_QTY, buy_cap - VE_QTY)
            if extra > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', ba, extra))
        return orders

    def _vev_option(self, product: str, od: OrderDepth, pos: int, S: float, T: float, data: dict, sig: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(od)
        ba = _ba(od)
        if bb is None or ba is None or S <= 0.0:
            return orders
        sigma = VEV_IV.get(product, 0.2)
        K = float(product.split('_')[1])
        fair = _bs_call(S, K, T, sigma)
        delta = _bs_delta(S, K, T, sigma)
        data[f'd_{int(K)}'] = delta
        lim = LIMITS.get(product, 300)
        buy_cap = lim - pos
        sell_cap = lim + pos
        skew = int(max(-5, min(5, -pos / 60)))
        ask_px = max(int(round(fair - VEV_ASK_EDGE + skew)), 1)
        bid_px = max(int(round(fair - VEV_BID_EDGE + skew)), 1)
        if ask_px <= bid_px:
            ask_px = bid_px + 1
        if ask_px <= 0:
            return orders
        if bb is not None and bid_px > bb:
            bid_px = bb
        if buy_cap > 0 and bid_px > 0:
            orders.append(Order(product, bid_px, min(VEV_QTY, buy_cap)))
        if sell_cap > 0:
            orders.append(Order(product, ask_px, -min(VEV_QTY, sell_cap)))
        if sig['mark01_active'] and product in MARK01_STRIKES and (sell_cap > VEV_QTY):
            extra_ask = max(int(round(fair - MARK01_ASK_EDGE + skew)), 1)
            remaining = sell_cap - VEV_QTY
            if remaining > 0 and extra_ask > 0:
                orders.append(Order(product, extra_ask, -min(VEV_QTY, remaining)))
        return orders

    def _delta_hedge(self, ve_od: OrderDepth, ve_pos: int, data: dict, positions: dict) -> List[Order]:
        orders: List[Order] = []
        bb = _bb(ve_od)
        ba = _ba(ve_od)
        if bb is None or ba is None:
            return orders
        net_delta = 0.0
        for prod in VEV_IV:
            K = int(prod.split('_')[1])
            vpos = positions.get(prod, 0)
            d = data.get(f'd_{K}', 0.5)
            net_delta += vpos * d
        ve_lim = LIMITS['VELVETFRUIT_EXTRACT']
        target = -int(round(net_delta))
        target = max(-ve_lim, min(ve_lim, target))
        needed = target - ve_pos
        DEAD_BAND = 5
        HEDGE_SIZE = 30
        if needed > DEAD_BAND:
            qty = min(needed, HEDGE_SIZE, ve_lim - ve_pos)
            if qty > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', ba, qty))
        elif needed < -DEAD_BAND:
            qty = min(-needed, HEDGE_SIZE, ve_lim + ve_pos)
            if qty > 0:
                orders.append(Order('VELVETFRUIT_EXTRACT', bb, -qty))
        return orders

    def run(self, state: TradingState):
        data = self._load(state.traderData)
        result: Dict[str, List[Order]] = {}
        pos = state.position
        T = self._calc_tte(state, data)
        sig = self._bot_signals(state)
        ve_od = state.order_depths.get('VELVETFRUIT_EXTRACT')
        S = 0.0
        if ve_od:
            b, a = (_bb(ve_od), _ba(ve_od))
            if b and a:
                S = (b + a) / 2.0
        if S <= 0.0:
            S = data.get('ve_ema', 5250.0)
        for product, od in state.order_depths.items():
            p = pos.get(product, 0)
            if product == 'HYDROGEL_PACK':
                orders = self._hydrogel(od, p, data)
            elif product == 'VELVETFRUIT_EXTRACT':
                orders = self._velvetfruit(od, p, data, sig)
            elif product in VEV_IV:
                orders = self._vev_option(product, od, p, S, T, data, sig)
            else:
                continue
            if orders:
                result[product] = orders
        if ve_od and S > 0.0:
            ve_pos = pos.get('VELVETFRUIT_EXTRACT', 0)
            hedge = self._delta_hedge(ve_od, ve_pos, data, pos)
            if hedge:
                existing = result.get('VELVETFRUIT_EXTRACT', [])
                result['VELVETFRUIT_EXTRACT'] = existing + hedge
        return (result, 0, json.dumps(data))