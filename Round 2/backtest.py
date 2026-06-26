from __future__ import annotations
import importlib.util
import json
import sys
import traceback
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

@dataclass
class OrderDepth:
    buy_orders: Dict[int, int] = field(default_factory=dict)
    sell_orders: Dict[int, int] = field(default_factory=dict)

@dataclass
class Order:
    symbol: str
    price: int
    quantity: int

@dataclass
class TradingState:
    timestamp: int
    order_depths: Dict[str, OrderDepth]
    position: Dict[str, int]
    traderData: str
POSITION_LIMITS: Dict[str, int] = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}

def load_data(prices_paths: List[str], trades_paths: List[str]) -> Tuple[pd.DataFrame, pd.DataFrame]:
    p_frames, t_frames = ([], [])
    offset = 0
    for pp, tp in zip(prices_paths, trades_paths):
        p = pd.read_csv(pp, sep=';')
        t = pd.read_csv(tp, sep=';')
        p['timestamp'] = p['timestamp'].astype(int) + offset
        t['timestamp'] = t['timestamp'].astype(int) + offset
        p_frames.append(p)
        t_frames.append(t)
        offset += int(p['timestamp'].max()) + 100
    return (pd.concat(p_frames, ignore_index=True), pd.concat(t_frames, ignore_index=True))

def _build_index(prices: pd.DataFrame, trades: pd.DataFrame) -> Tuple[List[int], Dict[int, Dict[str, Any]]]:
    idx: Dict[int, Dict[str, Any]] = {}
    for _, row in prices.iterrows():
        ts, prod = (int(row['timestamp']), str(row['product']))
        if ts not in idx:
            idx[ts] = {}
        if prod not in idx[ts]:
            idx[ts][prod] = {'book': None, 'buy_pool': [], 'sell_pool': []}
        bk = OrderDepth()
        for lvl in (1, 2, 3):
            bp = row.get(f'bid_price_{lvl}')
            bv = row.get(f'bid_volume_{lvl}')
            ap = row.get(f'ask_price_{lvl}')
            av = row.get(f'ask_volume_{lvl}')
            if _ok(bp) and _ok(bv) and (bp > 0):
                bk.buy_orders[int(bp)] = int(bv)
            if _ok(ap) and _ok(av) and (ap > 0):
                bk.sell_orders[int(ap)] = -int(av)
        idx[ts][prod]['book'] = bk
    for _, row in trades.iterrows():
        ts, sym = (int(row['timestamp']), str(row['symbol']))
        px, qty = (float(row['price']), int(row['quantity']))
        if ts in idx and sym in idx[ts]:
            idx[ts][sym]['buy_pool'].append([px, qty])
            idx[ts][sym]['sell_pool'].append([px, qty])
    return (sorted(idx.keys()), idx)

def _ok(v) -> bool:
    try:
        return v is not None and (not (isinstance(v, float) and np.isnan(v)))
    except Exception:
        return False

def _execute(orders: List[Order], book: OrderDepth, buy_pool: List[List], sell_pool: List[List], position: int, limit: int, product: str) -> Tuple[List[Tuple[int, float, str]], int, List[str]]:
    fills: List[Tuple[int, float, str]] = []
    warns: List[str] = []
    if not orders:
        return (fills, position, warns)
    max_buy = sum((o.quantity for o in orders if o.quantity > 0))
    max_sell = sum((-o.quantity for o in orders if o.quantity < 0))
    if position + max_buy > limit or position - max_sell < -limit:
        warns.append(f'[{product}] limit violation → all orders cancelled (pos={position} max_buy={max_buy} max_sell={max_sell} limit={limit})')
        return (fills, position, warns)
    best_bid = max(book.buy_orders) if book.buy_orders else None
    best_ask = min(book.sell_orders) if book.sell_orders else None
    sim_pos = position
    buy_orders = sorted([o for o in orders if o.quantity > 0], key=lambda o: -o.price)
    sell_orders = sorted([o for o in orders if o.quantity < 0], key=lambda o: o.price)
    for order in buy_orders:
        px = order.price
        qty = order.quantity
        cap = limit - sim_pos
        if cap <= 0:
            warns.append(f'[{product}] buy @ {px} skipped: at limit')
            continue
        fq, fp, ft = (0, 0.0, '')
        if best_ask is not None and px >= best_ask:
            avail = -book.sell_orders[best_ask]
            fq = min(qty, avail, cap)
            fp = float(best_ask)
            ft = 'AGG_BUY'
        elif best_ask is not None:
            need = min(qty, cap)
            for slot in buy_pool:
                if need <= 0:
                    break
                tp, tq = slot
                if tp <= px and tq > 0:
                    take = min(tq, need)
                    slot[1] -= take
                    fq += take
                    need -= take
            if fq > 0:
                fp = float(px)
                ft = 'PASS_BUY'
        if fq > 0:
            fills.append((fq, fp, ft))
            sim_pos += fq
    for order in sell_orders:
        px = order.price
        qty = -order.quantity
        cap = limit + sim_pos
        if cap <= 0:
            warns.append(f'[{product}] sell @ {px} skipped: at short limit')
            continue
        fq, fp, ft = (0, 0.0, '')
        if best_bid is not None and px <= best_bid:
            avail = book.buy_orders[best_bid]
            fq = min(qty, avail, cap)
            fp = float(best_bid)
            ft = 'AGG_SELL'
        elif best_bid is not None:
            need = min(qty, cap)
            for slot in sell_pool:
                if need <= 0:
                    break
                tp, tq = slot
                if tp >= px and tq > 0:
                    take = min(tq, need)
                    slot[1] -= take
                    fq += take
                    need -= take
            if fq > 0:
                fp = float(px)
                ft = 'PASS_SELL'
        if fq > 0:
            fills.append((-fq, fp, ft))
            sim_pos -= fq
    return (fills, sim_pos, warns)

def _load_trader(path: str):
    stub = type(sys)('datamodel')
    stub.Order = Order
    stub.OrderDepth = OrderDepth
    stub.TradingState = TradingState
    sys.modules['datamodel'] = stub
    spec = importlib.util.spec_from_file_location('_trader', path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:
        raise RuntimeError(f'Cannot load trader {path}: {e}\n{traceback.format_exc()}')
    if not hasattr(mod, 'Trader'):
        raise RuntimeError(f'No class Trader in {path}')
    return mod.Trader()

def run_backtest(trader_path: str, prices_paths: List[str], trades_paths: List[str], verbose: bool=False) -> Dict[str, Any]:
    try:
        trader = _load_trader(trader_path)
    except Exception as e:
        return {'error': str(e)}
    prices, trades = load_data(prices_paths, trades_paths)
    timestamps, idx = _build_index(prices, trades)
    products = list(POSITION_LIMITS.keys())
    positions: Dict[str, int] = {p: 0 for p in products}
    cash: Dict[str, float] = {p: 0.0 for p in products}
    last_mid: Dict[str, float] = {p: 0.0 for p in products}
    tdata = ''
    equity_rows: List[Dict] = []
    trade_rows: List[Dict] = []
    warn_log: List[Dict] = []
    day_start_ts = timestamps[0]
    day_start_pnl = 0.0
    per_day_pnl: Dict[str, float] = {}
    day_num = 0
    for ts in timestamps:
        tick = idx[ts]
        if ts > day_start_ts and ts - day_start_ts > 1000000:
            prev_pnl = equity_rows[-1]['total_pnl'] if equity_rows else 0.0
            per_day_pnl[f'day_{day_num}'] = round(prev_pnl - day_start_pnl, 2)
            day_start_pnl = prev_pnl
            day_start_ts = ts
            day_num += 1
        depths: Dict[str, OrderDepth] = {}
        for prod in products:
            depths[prod] = tick[prod]['book'] if prod in tick and tick[prod]['book'] else OrderDepth()
        state = TradingState(timestamp=ts, order_depths=depths, position=dict(positions), traderData=tdata)
        try:
            res = trader.run(state)
        except Exception:
            warn_log.append({'ts': ts, 'type': 'CRASH', 'msg': traceback.format_exc()})
            res = ({}, 0, tdata)
        if isinstance(res, tuple) and len(res) >= 3:
            odict, _, new_td = (res[0], res[1], res[2])
        elif isinstance(res, tuple) and len(res) == 2:
            odict, _ = res
            new_td = tdata
        else:
            odict = {}
            new_td = tdata
        tdata = new_td if isinstance(new_td, str) else json.dumps(new_td)
        for prod in products:
            raw = odict.get(prod) or []
            if not raw:
                continue
            orders: List[Order] = []
            for o in raw:
                try:
                    orders.append(Order(o.symbol, int(o.price), int(o.quantity)))
                except Exception:
                    pass
            if not orders:
                continue
            td = tick.get(prod, {})
            book = td.get('book') or OrderDepth()
            bpool = [list(x) for x in td.get('buy_pool', [])]
            spool = [list(x) for x in td.get('sell_pool', [])]
            fills, new_pos, warns = _execute(orders, book, bpool, spool, positions[prod], POSITION_LIMITS[prod], prod)
            positions[prod] = new_pos
            for w in warns:
                warn_log.append({'ts': ts, 'product': prod, 'msg': w})
            for fq, fp, ft in fills:
                cash[prod] -= fq * fp
                trade_rows.append({'ts': ts, 'product': prod, 'qty': fq, 'price': fp, 'type': ft, 'pos_after': positions[prod]})
                if verbose:
                    side = 'BUY ' if fq > 0 else 'SELL'
                    print(f'  ts={ts:>9}  {prod:>25}  {side} {abs(fq):>3} @ {fp:>9.2f}  pos={positions[prod]:>5}  [{ft}]')
        row: Dict[str, Any] = {'ts': ts}
        total = 0.0
        for prod in products:
            mid = _get_mid(tick.get(prod, {}).get('book'))
            if mid is not None:
                last_mid[prod] = mid
            mtm = cash[prod] + positions[prod] * last_mid[prod]
            total += mtm
            row[f'{prod}_pos'] = positions[prod]
            row[f'{prod}_mtm'] = round(mtm, 2)
            row[f'{prod}_mid'] = round(last_mid[prod], 2)
        row['total_pnl'] = round(total, 2)
        equity_rows.append(row)
    final_mtm = equity_rows[-1]['total_pnl'] if equity_rows else 0.0
    per_day_pnl[f'day_{day_num}'] = round(final_mtm - day_start_pnl, 2)
    final_pnl = {}
    for prod in products:
        last_book = next((idx[ts][prod]['book'] for ts in reversed(timestamps) if prod in idx[ts] and idx[ts][prod]['book']), None)
        ep = _conservative_exit(last_book, positions[prod], last_mid[prod])
        final_pnl[prod] = round(cash[prod] + positions[prod] * ep, 2)
    eq = pd.DataFrame(equity_rows)
    tl = pd.DataFrame(trade_rows) if trade_rows else pd.DataFrame()
    return {'equity_curve': eq, 'trade_log': tl, 'warning_log': warn_log, 'metrics': _metrics(eq, tl), 'final_pnl': final_pnl, 'total_final_pnl': round(sum(final_pnl.values()), 2), 'per_day_pnl': per_day_pnl, 'positions': dict(positions)}

def _get_mid(book: Optional[OrderDepth]) -> Optional[float]:
    if not book:
        return None
    if book.buy_orders and book.sell_orders:
        return (max(book.buy_orders) + min(book.sell_orders)) / 2.0
    if book.buy_orders:
        return float(max(book.buy_orders))
    if book.sell_orders:
        return float(min(book.sell_orders))
    return None

def _conservative_exit(book: Optional[OrderDepth], pos: int, fallback: float) -> float:
    if pos > 0 and book and book.buy_orders:
        return float(max(book.buy_orders))
    if pos < 0 and book and book.sell_orders:
        return float(min(book.sell_orders))
    if book:
        m = _get_mid(book)
        if m is not None:
            return m
    return fallback

def _metrics(eq: pd.DataFrame, tl: pd.DataFrame) -> Dict:
    if eq.empty:
        return {}
    pnl = eq['total_pnl'].values
    rets = np.diff(pnl)
    mu = float(np.mean(rets))
    sig = float(np.std(rets))
    sharpe = float(mu / sig * np.sqrt(len(rets))) if sig > 0 else 0.0
    rmax = np.maximum.accumulate(pnl)
    dd = pnl - rmax
    mdd = float(dd.min())
    mdd_idx = int(np.argmin(dd))
    mdd_pct = float(mdd / rmax[mdd_idx] * 100) if rmax[mdd_idx] != 0 else 0.0
    rts: List[float] = []
    if not tl.empty:
        for prod in tl['product'].unique():
            sub = tl[tl['product'] == prod]
            queue: List[Tuple[int, float]] = []
            for _, r in sub.iterrows():
                q, p = (int(r['qty']), float(r['price']))
                if q > 0:
                    queue.append((q, p))
                else:
                    sq = -q
                    while sq > 0 and queue:
                        bq, bp = queue[0]
                        m = min(sq, bq)
                        rts.append(m * (p - bp))
                        sq -= m
                        if m == bq:
                            queue.pop(0)
                        else:
                            queue[0] = (bq - m, bp)
    wins = [x for x in rts if x > 0]
    loses = [x for x in rts if x < 0]
    prod_summary = {}
    if not tl.empty:
        for prod in tl['product'].unique():
            sub = tl[tl['product'] == prod]
            prod_summary[prod] = {'n_trades': len(sub), 'vol_bought': int(sub[sub['qty'] > 0]['qty'].sum()), 'vol_sold': int(-sub[sub['qty'] < 0]['qty'].sum()), 'agg_trades': int(sub['type'].str.startswith('AGG').sum()), 'pass_trades': int(sub['type'].str.startswith('PASS').sum())}
    return {'final_pnl': round(float(pnl[-1]), 2), 'peak_pnl': round(float(pnl.max()), 2), 'trough_pnl': round(float(pnl.min()), 2), 'max_drawdown': round(mdd, 2), 'max_dd_pct': round(mdd_pct, 2), 'sharpe': round(sharpe, 4), 'win_rate_pct': round(100 * len(wins) / len(rts), 2) if rts else 0.0, 'avg_win': round(float(np.mean(wins)), 2) if wins else 0.0, 'avg_loss': round(float(np.mean(loses)), 2) if loses else 0.0, 'profit_factor': round(abs(np.mean(wins) / np.mean(loses)), 4) if loses and wins else float('inf'), 'n_trades': len(tl) if not tl.empty else 0, 'n_round_trips': len(rts), 'total_ticks': len(eq), 'per_product': prod_summary}
if __name__ == '__main__':
    prices = ['./ROUND_2/prices_round_2_day_-1.csv', './ROUND_2/prices_round_2_day_0.csv', './ROUND_2/prices_round_2_day_1.csv']
    trades = ['./ROUND_2/trades_round_2_day_-1.csv', './ROUND_2/trades_round_2_day_0.csv', './ROUND_2/trades_round_2_day_1.csv']
    r = run_backtest('strategyA8117.py', prices, trades)
    print(r)
    print(r['final_pnl'])