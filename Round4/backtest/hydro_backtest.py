from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Dict, Iterable, List, Tuple
import argparse
import json
import math
import os
import pandas as pd
import numpy as np
PRODUCT = 'HYDROGEL_PACK'

@dataclass(frozen=True)
class Params:
    lookback: int
    entry_z: float
    exit_z: float
    stop_z: float
    max_hold: int
    size: int
    min_spread: int
    min_recent_trades: int
    activity_window: int

def load_data(data_dir: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    data_path = Path(data_dir)
    price_files = sorted(data_path.glob('prices_round_4_day_*.csv'))
    trade_files = sorted(data_path.glob('trades_round_4_day_*.csv'))
    if not price_files:
        raise FileNotFoundError(f'No prices_round_4_day_*.csv found in {data_dir}')
    if not trade_files:
        raise FileNotFoundError(f'No trades_round_4_day_*.csv found in {data_dir}')
    prices = pd.concat([pd.read_csv(f, sep=';') for f in price_files], ignore_index=True)
    trade_frames = []
    for f in trade_files:
        df = pd.read_csv(f, sep=';')
        name = f.name
        day = int(name.split('_day_')[1].split('(')[0].split('.')[0])
        df['day'] = day
        trade_frames.append(df)
    trades = pd.concat(trade_frames, ignore_index=True)
    return (prices, trades)

def build_hydro_frame(prices: pd.DataFrame, trades: pd.DataFrame) -> pd.DataFrame:
    hp = prices.loc[prices['product'] == PRODUCT, ['day', 'timestamp', 'bid_price_1', 'ask_price_1', 'mid_price']].copy()
    hp = hp.sort_values(['day', 'timestamp']).reset_index(drop=True)
    hp['spread'] = hp['ask_price_1'] - hp['bid_price_1']
    hydro_trades = trades.loc[trades['symbol'] == PRODUCT, ['day', 'timestamp', 'price', 'quantity']].copy()
    if hydro_trades.empty:
        hp['trade_count'] = 0
    else:
        trade_counts = hydro_trades.groupby(['day', 'timestamp'])['quantity'].sum().rename('trade_count').reset_index()
        hp = hp.merge(trade_counts, on=['day', 'timestamp'], how='left')
        hp['trade_count'] = hp['trade_count'].fillna(0).astype(int)
    return hp

def precompute_indicators(hp: pd.DataFrame, lookbacks: Iterable[int], activity_window: int) -> Dict[int, Dict[str, np.ndarray]]:
    out: Dict[int, Dict[str, np.ndarray]] = {}
    mid = hp['mid_price'].astype(float)
    for lb in sorted(set(lookbacks)):
        mean = hp.groupby('day')['mid_price'].transform(lambda s: s.rolling(lb, min_periods=lb).mean()).to_numpy(dtype=float)
        std = hp.groupby('day')['mid_price'].transform(lambda s: s.rolling(lb, min_periods=lb).std(ddof=0)).to_numpy(dtype=float)
        out[lb] = {'mean': mean, 'std': std}
    out[-1] = {'trade_roll_cache': {}}
    return out

def backtest_day(day_df: pd.DataFrame, mean: np.ndarray, std: np.ndarray, trade_roll: np.ndarray, p: Params) -> Tuple[float, int, int]:
    mids = day_df['mid_price'].to_numpy(dtype=float)
    bids = day_df['bid_price_1'].to_numpy(dtype=float)
    asks = day_df['ask_price_1'].to_numpy(dtype=float)
    spreads = day_df['spread'].to_numpy(dtype=float)
    pnl = 0.0
    trades_count = 0
    wins = 0
    pos = 0
    entry_px = 0.0
    entry_i = -1
    entry_z = 0.0
    for i in range(len(day_df)):
        if np.isnan(std[i]) or std[i] <= 1e-12:
            continue
        z = (mids[i] - mean[i]) / std[i]
        active = trade_roll[i] >= p.min_recent_trades
        if pos == 0:
            if spreads[i] < p.min_spread or not active:
                continue
            if z <= -p.entry_z:
                pos = p.size
                entry_px = asks[i]
                entry_i = i
                entry_z = z
                trades_count += 1
            elif z >= p.entry_z:
                pos = -p.size
                entry_px = bids[i]
                entry_i = i
                entry_z = z
                trades_count += 1
        elif pos > 0:
            hold = i - entry_i
            should_exit = z >= -p.exit_z or z <= -p.stop_z or hold >= p.max_hold
            if should_exit:
                exit_px = bids[i]
                trade_pnl = (exit_px - entry_px) * pos
                pnl += trade_pnl
                wins += int(trade_pnl > 0)
                pos = 0
                entry_px = 0.0
                entry_i = -1
                entry_z = 0.0
                trades_count += 1
        else:
            hold = i - entry_i
            should_exit = z <= p.exit_z or z >= p.stop_z or hold >= p.max_hold
            if should_exit:
                exit_px = asks[i]
                trade_pnl = (entry_px - exit_px) * -pos
                pnl += trade_pnl
                wins += int(trade_pnl > 0)
                pos = 0
                entry_px = 0.0
                entry_i = -1
                entry_z = 0.0
                trades_count += 1
    if pos > 0:
        trade_pnl = (bids[-1] - entry_px) * pos
        pnl += trade_pnl
        wins += int(trade_pnl > 0)
        trades_count += 1
    elif pos < 0:
        trade_pnl = (entry_px - asks[-1]) * -pos
        pnl += trade_pnl
        wins += int(trade_pnl > 0)
        trades_count += 1
    return (pnl, trades_count, wins)

def backtest(hp: pd.DataFrame, indicators: Dict[int, Dict[str, np.ndarray]], p: Params) -> Dict[str, float]:
    total_pnl = 0.0
    total_trades = 0
    total_wins = 0
    day_pnls = []
    for day, day_df in hp.groupby('day', sort=True):
        idx = day_df.index.to_numpy()
        mean = indicators[p.lookback]['mean'][idx]
        std = indicators[p.lookback]['std'][idx]
        trade_roll = indicators[-1]['trade_roll'][idx]
        pnl, trades_count, wins = backtest_day(day_df.reset_index(drop=True), mean, std, trade_roll, p)
        total_pnl += pnl
        total_trades += trades_count
        total_wins += wins
        day_pnls.append(pnl)
    day_pnls = np.array(day_pnls, dtype=float)
    return {'pnl': float(total_pnl), 'trades': int(total_trades), 'win_trades': int(total_wins), 'days': int(len(day_pnls)), 'avg_day_pnl': float(day_pnls.mean()) if len(day_pnls) else 0.0, 'std_day_pnl': float(day_pnls.std(ddof=0)) if len(day_pnls) else 0.0, 'sharpe_like': float(day_pnls.mean() / (day_pnls.std(ddof=0) + 1e-09)) if len(day_pnls) else 0.0}

def sweep(hp: pd.DataFrame, indicators: Dict[int, Dict[str, np.ndarray]], n_samples: int=250, seed: int=7) -> pd.DataFrame:
    lookbacks = [20, 30, 40, 50, 60, 80, 100, 120, 150]
    entry_zs = [0.75, 1.0, 1.25, 1.5, 1.75, 2.0]
    exit_zs = [0.0, 0.1, 0.25, 0.5]
    stop_zs = [2.0, 2.5, 3.0, 3.5]
    max_holds = [10, 20, 40, 80, 120]
    sizes = [10, 20, 40, 60, 80]
    min_spreads = [14, 15, 16]
    min_recent_trades = [0, 1, 2, 4]
    activity_windows = [1, 3, 5]
    rng = np.random.default_rng(seed)
    cache = indicators[-1]['trade_roll_cache']
    rows = []
    for _ in range(n_samples):
        lb = int(rng.choice(lookbacks))
        entry_z = float(rng.choice(entry_zs))
        exit_z = float(rng.choice(exit_zs))
        if exit_z >= entry_z:
            continue
        stop_z = float(rng.choice(stop_zs))
        if stop_z <= entry_z:
            continue
        max_hold = int(rng.choice(max_holds))
        size = int(rng.choice(sizes))
        min_spread = int(rng.choice(min_spreads))
        mrt = int(rng.choice(min_recent_trades))
        aw = int(rng.choice(activity_windows))
        p = Params(lookback=lb, entry_z=entry_z, exit_z=exit_z, stop_z=stop_z, max_hold=max_hold, size=size, min_spread=min_spread, min_recent_trades=mrt, activity_window=aw)
        if aw not in cache:
            cache[aw] = hp.groupby('day')['trade_count'].transform(lambda s: s.rolling(aw, min_periods=1).sum()).to_numpy(dtype=float)
        indicators[-1]['trade_roll'] = cache[aw]
        stats = backtest(hp, indicators, p)
        rows.append({**p.__dict__, **stats})
    out = pd.DataFrame(rows)
    return out.sort_values(['pnl', 'sharpe_like', 'trades'], ascending=[False, False, False]).reset_index(drop=True)

def main():
    parser = argparse.ArgumentParser(description='Hydrogel mean-reversion parameter sweep backtester')
    parser.add_argument('--data-dir', default='.', help='Directory containing prices_round_4_day_*.csv and trades_round_4_day_*.csv')
    parser.add_argument('--top', type=int, default=20, help='How many best parameter sets to print')
    parser.add_argument('--samples', type=int, default=250, help='How many random parameter sets to test')
    parser.add_argument('--out', default='', help='Optional CSV path for full sweep results')
    args = parser.parse_args()
    prices, trades = load_data(args.data_dir)
    hp = build_hydro_frame(prices, trades)
    if hp.empty:
        raise RuntimeError('No HYDROGEL_PACK rows found.')
    lookbacks = [20, 30, 40, 50, 60, 80, 100, 120, 150]
    indicators = precompute_indicators(hp, lookbacks=lookbacks, activity_window=3)
    results = sweep(hp, indicators, n_samples=args.samples)
    cols = ['pnl', 'trades', 'sharpe_like', 'lookback', 'entry_z', 'exit_z', 'stop_z', 'max_hold', 'size', 'min_spread', 'min_recent_trades', 'activity_window']
    print(results[cols].head(args.top).to_string(index=False))
    if args.out:
        results.to_csv(args.out, index=False)
        print(f'\nSaved full sweep to {args.out}')
if __name__ == '__main__':
    main()