from __future__ import annotations
import argparse
import glob
import os
from dataclasses import dataclass
from itertools import product
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
PRODUCT = 'HYDROGEL_PACK'

@dataclass
class Snapshot:
    idx: int
    day: int
    timestamp: int
    bid: float
    bid_vol: int
    ask: float
    ask_vol: int
    mid: float
    spread: float
    trade_count: int
    min_trade_price: Optional[float]
    max_trade_price: Optional[float]

@dataclass
class ActiveTrade:
    entry_idx: int
    exit_idx: int
    side: int
    entry_price: float
    qty: int
    d: int

def load_prices(data_dir: str, product: str=PRODUCT) -> pd.DataFrame:
    files = sorted(glob.glob(os.path.join(data_dir, 'prices_round_4_day_*.csv')))
    if not files:
        raise FileNotFoundError(f'No prices_round_4_day_*.csv files found in {data_dir}')
    frames = []
    for f in files:
        df = pd.read_csv(f, sep=';')
        if 'product' not in df.columns:
            continue
        df = df[df['product'] == product].copy()
        if df.empty:
            continue
        df = df[['day', 'timestamp', 'bid_price_1', 'bid_volume_1', 'ask_price_1', 'ask_volume_1', 'mid_price']]
        frames.append(df)
    if not frames:
        raise ValueError(f'No rows for {product} in price files.')
    out = pd.concat(frames, ignore_index=True)
    out = out.sort_values(['day', 'timestamp']).reset_index(drop=True)
    out = out.rename(columns={'bid_price_1': 'bid', 'bid_volume_1': 'bid_vol', 'ask_price_1': 'ask', 'ask_volume_1': 'ask_vol', 'mid_price': 'mid'})
    out['spread'] = out['ask'] - out['bid']
    return out

def load_trades(data_dir: str, product: str=PRODUCT) -> pd.DataFrame:
    files = sorted(glob.glob(os.path.join(data_dir, 'trades_round_4_day_*.csv')))
    if not files:
        raise FileNotFoundError(f'No trades_round_4_day_*.csv files found in {data_dir}')
    frames = []
    for f in files:
        df = pd.read_csv(f, sep=';')
        if 'symbol' not in df.columns:
            continue
        df = df[df['symbol'] == product].copy()
        if df.empty:
            continue
        day_str = os.path.basename(f).split('_day_')[1]
        day = int(day_str.split('(')[0].split('.')[0])
        df['day'] = day
        frames.append(df[['day', 'timestamp', 'price', 'quantity', 'buyer', 'seller']])
    if not frames:
        raise ValueError(f'No rows for {product} in trade files.')
    out = pd.concat(frames, ignore_index=True)
    out = out.sort_values(['day', 'timestamp']).reset_index(drop=True)
    return out

def build_snapshots(prices: pd.DataFrame, trades: pd.DataFrame) -> List[Snapshot]:
    trades_by_key: Dict[Tuple[int, int], pd.DataFrame] = {(int(day), int(ts)): grp for (day, ts), grp in trades.groupby(['day', 'timestamp'])}
    snapshots: List[Snapshot] = []
    idx = 0
    for (day, ts), grp in prices.groupby(['day', 'timestamp'], sort=True):
        row = grp.iloc[0]
        key = (int(day), int(ts))
        tdf = trades_by_key.get(key)
        if tdf is None or tdf.empty:
            trade_count = 0
            min_tp = None
            max_tp = None
        else:
            trade_count = int(tdf['quantity'].sum())
            min_tp = float(tdf['price'].min())
            max_tp = float(tdf['price'].max())
        snapshots.append(Snapshot(idx=idx, day=int(day), timestamp=int(ts), bid=float(row['bid']), bid_vol=int(row['bid_vol']), ask=float(row['ask']), ask_vol=int(row['ask_vol']), mid=float(row['mid']), spread=float(row['spread']), trade_count=trade_count, min_trade_price=min_tp, max_trade_price=max_tp))
        idx += 1
    return snapshots

def recent_trade_count(trades: pd.DataFrame, day: int, ts: int, window: int) -> int:
    lo = max(0, ts - window + 1)
    sub = trades[(trades['day'] == day) & (trades['timestamp'] >= lo) & (trades['timestamp'] <= ts)]
    return int(sub['quantity'].sum()) if not sub.empty else 0

def imbalance(s: Snapshot) -> float:
    denom = s.bid_vol + s.ask_vol
    if denom <= 0:
        return 0.0
    return (s.bid_vol - s.ask_vol) / denom

def microprice(s: Snapshot) -> float:
    denom = s.bid_vol + s.ask_vol
    if denom <= 0:
        return s.mid
    return (s.ask * s.bid_vol + s.bid * s.ask_vol) / denom

def fill_buy(s: Snapshot, quote: float) -> bool:
    if quote >= s.ask:
        return True
    if s.min_trade_price is not None and s.min_trade_price <= quote:
        return True
    return False

def fill_sell(s: Snapshot, quote: float) -> bool:
    if quote <= s.bid:
        return True
    if s.max_trade_price is not None and s.max_trade_price >= quote:
        return True
    return False

def choose_best_d(stats: Dict[int, Dict[str, float]], levels: List[int], fallback: int) -> int:
    best_d = fallback
    best_score = -1e+18
    for d in levels:
        st = stats.get(d, {'pnl': 0.0, 'n': 0.0})
        if st['n'] <= 0:
            score = -1000000000.0
        else:
            score = st['pnl'] / st['n']
        if score > best_score:
            best_score = score
            best_d = d
    return best_d

def backtest(snapshots: List[Snapshot], trades: pd.DataFrame, levels: List[int], imbalance_th: float, min_spread: float, min_recent_trades: int, activity_window: int, hold_bars: int, size: int) -> Dict[str, float]:
    stats: Dict[int, Dict[str, float]] = {d: {'pnl': 0.0, 'n': 0.0} for d in levels}
    active: List[ActiveTrade] = []
    pnl = 0.0
    trade_count = 0
    for i, s in enumerate(snapshots):
        still_active: List[ActiveTrade] = []
        for a in active:
            if i >= a.exit_idx:
                exit_price = s.bid if a.side == 1 else s.ask
                trade_pnl = (exit_price - a.entry_price) * a.side * a.qty
                pnl += trade_pnl
                st = stats.setdefault(a.d, {'pnl': 0.0, 'n': 0.0})
                st['pnl'] += trade_pnl
                st['n'] += 1
            else:
                still_active.append(a)
        active = still_active
        rc = recent_trade_count(trades, s.day, s.timestamp, activity_window)
        if s.spread < min_spread:
            continue
        if rc < min_recent_trades:
            continue
        imb = imbalance(s)
        if abs(imb) < imbalance_th:
            continue
        side = 1 if imb > 0 else -1
        best_d = choose_best_d(stats, levels, fallback=7)
        quote = s.mid - best_d if side == 1 else s.mid + best_d
        filled = fill_buy(s, quote) if side == 1 else fill_sell(s, quote)
        if not filled:
            continue
        active.append(ActiveTrade(entry_idx=i, exit_idx=i + hold_bars, side=side, entry_price=quote, qty=size, d=best_d))
        trade_count += 1
    if snapshots:
        last = snapshots[-1]
        for a in active:
            exit_price = last.bid if a.side == 1 else last.ask
            trade_pnl = (exit_price - a.entry_price) * a.side * a.qty
            pnl += trade_pnl
            st = stats.setdefault(a.d, {'pnl': 0.0, 'n': 0.0})
            st['pnl'] += trade_pnl
            st['n'] += 1
    per_trade_returns = []
    for d in levels:
        st = stats.get(d, {'pnl': 0.0, 'n': 0.0})
        if st['n'] > 0:
            per_trade_returns.append(st['pnl'] / st['n'])
    sharpe_like = float(np.mean(per_trade_returns) / (np.std(per_trade_returns) + 1e-09)) if per_trade_returns else 0.0
    return {'pnl': float(pnl), 'trades': int(trade_count), 'sharpe_like': float(sharpe_like)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data-dir', default='')
    ap.add_argument('--top', type=int, default=20)
    args = ap.parse_args()
    prices = load_prices(args.data_dir, PRODUCT)
    trades = load_trades(args.data_dir, PRODUCT)
    snapshots = build_snapshots(prices, trades)
    grid = {'levels': [[5, 6, 7, 8, 9], [6, 7, 8], [6, 7, 8, 9, 10]], 'imbalance_th': [0.35, 0.45, 0.55, 0.65], 'min_spread': [14, 15, 16, 17], 'min_recent_trades': [1, 2, 4, 6], 'activity_window': [100, 300, 500, 1000], 'hold_bars': [1, 2, 3, 4, 5, 8, 10], 'size': [10, 20, 30, 40]}
    rows = []
    for lvls, imb_th, ms, mrt, aw, hb, sz in product(grid['levels'], grid['imbalance_th'], grid['min_spread'], grid['min_recent_trades'], grid['activity_window'], grid['hold_bars'], grid['size']):
        r = backtest(snapshots=snapshots, trades=trades, levels=lvls, imbalance_th=imb_th, min_spread=ms, min_recent_trades=mrt, activity_window=aw, hold_bars=hb, size=sz)
        rows.append({**r, 'levels': ','.join(map(str, lvls)), 'imbalance_th': imb_th, 'min_spread': ms, 'min_recent_trades': mrt, 'activity_window': aw, 'hold_bars': hb, 'size': sz})
    out = pd.DataFrame(rows).sort_values(['pnl', 'sharpe_like', 'trades'], ascending=[False, False, False]).reset_index(drop=True)
    pd.set_option('display.max_columns', None)
    print(out.head(args.top).to_string(index=False))
if __name__ == '__main__':
    main()