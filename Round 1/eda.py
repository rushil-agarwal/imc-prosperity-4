import os
import glob
import argparse
import math
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
warnings.filterwarnings('ignore')
PRODUCTS = ['ASH_COATED_OSMIUM', 'INTARIAN_PEPPER_ROOT']

def load_all_prices(data_dir: str) -> pd.DataFrame:
    files = sorted(glob.glob(os.path.join(data_dir, 'prices_round_1_day_*.csv')))
    if not files:
        raise FileNotFoundError('No prices_round_1_day_*.csv files found.')
    dfs = []
    for f in files:
        df = pd.read_csv(f, sep=';')
        day = int(df['day'].iloc[0])
        df['source_file'] = os.path.basename(f)
        df['day'] = day
        dfs.append(df)
    out = pd.concat(dfs, ignore_index=True)
    return out

def load_all_trades(data_dir: str) -> pd.DataFrame:
    files = sorted(glob.glob(os.path.join(data_dir, 'trades_round_1_day_*.csv')))
    if not files:
        raise FileNotFoundError('No trades_round_1_day_*.csv files found.')
    dfs = []
    for f in files:
        df = pd.read_csv(f, sep=';')
        day = int(os.path.basename(f).split('_day_')[-1].replace('.csv', ''))
        df['day'] = day
        df['source_file'] = os.path.basename(f)
        dfs.append(df)
    out = pd.concat(dfs, ignore_index=True)
    return out

def clean_prices(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = df[df['product'].isin(PRODUCTS)].copy()
    num_cols = ['bid_price_1', 'bid_volume_1', 'bid_price_2', 'bid_volume_2', 'bid_price_3', 'bid_volume_3', 'ask_price_1', 'ask_volume_1', 'ask_price_2', 'ask_volume_2', 'ask_price_3', 'ask_volume_3', 'mid_price', 'profit_and_loss', 'timestamp', 'day']
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    df['valid_top'] = df['bid_price_1'].notna() & df['ask_price_1'].notna() & (df['bid_price_1'] > 0) & (df['ask_price_1'] > 0)
    return df

def clean_trades(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = df[df['symbol'].isin(PRODUCTS)].copy()
    for c in ['timestamp', 'price', 'quantity', 'day']:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    return df

def add_features(price_df: pd.DataFrame) -> pd.DataFrame:
    df = price_df.copy()
    df['spread'] = df['ask_price_1'] - df['bid_price_1']
    df['mid'] = df['mid_price']
    df['imbalance'] = (df['bid_volume_1'].fillna(0) - df['ask_volume_1'].fillna(0)) / (df['bid_volume_1'].fillna(0) + df['ask_volume_1'].fillna(0) + 1e-09)
    df['microprice'] = (df['ask_price_1'] * df['bid_volume_1'].fillna(0) + df['bid_price_1'] * df['ask_volume_1'].fillna(0)) / (df['bid_volume_1'].fillna(0) + df['ask_volume_1'].fillna(0) + 1e-09)
    df = df.sort_values(['product', 'day', 'timestamp']).reset_index(drop=True)
    df['ret'] = df.groupby('product')['mid'].diff()
    df['abs_ret'] = df['ret'].abs()
    df['fwd_ret_1'] = df.groupby('product')['mid'].diff(-1) * -1
    df['roll_mid_mean_25'] = df.groupby('product')['mid'].transform(lambda s: s.rolling(25, min_periods=5).mean())
    df['roll_mid_std_25'] = df.groupby('product')['mid'].transform(lambda s: s.rolling(25, min_periods=5).std())
    df['z_25'] = (df['mid'] - df['roll_mid_mean_25']) / (df['roll_mid_std_25'] + 1e-09)
    return df

def autocorr(x: pd.Series, lag: int) -> float:
    s = x.dropna()
    if len(s) <= lag + 2:
        return np.nan
    return s.autocorr(lag=lag)

def summarize_product(df: pd.DataFrame, product: str) -> pd.Series:
    g = df[(df['product'] == product) & df['valid_top']].copy()
    g = g.sort_values(['day', 'timestamp'])
    if g.empty:
        return pd.Series({'product': product, 'rows': 0})
    mid = g['mid'].astype(float)
    ret = g['ret'].astype(float)
    x = np.arange(len(mid), dtype=float)
    slope = np.polyfit(x, mid.values, 1)[0] if len(mid) > 2 else np.nan
    spread_mean = g['spread'].mean()
    spread_med = g['spread'].median()
    mid_range = mid.max() - mid.min()
    trade_count = 0
    trade_qty = 0
    return pd.Series({'product': product, 'rows': len(g), 'days': g['day'].nunique(), 'mid_start': mid.iloc[0], 'mid_end': mid.iloc[-1], 'mid_min': mid.min(), 'mid_max': mid.max(), 'mid_range': mid_range, 'mid_mean': mid.mean(), 'mid_std': mid.std(), 'ret_mean': ret.mean(), 'ret_std': ret.std(), 'ret_acf_1': autocorr(ret, 1), 'ret_acf_2': autocorr(ret, 2), 'ret_acf_5': autocorr(ret, 5), 'spread_mean': spread_mean, 'spread_median': spread_med, 'imbalance_mean': g['imbalance'].mean(), 'imbalance_std': g['imbalance'].std(), 'microprice_minus_mid_mean': (g['microprice'] - g['mid']).mean(), 'slope_per_tick': slope, 'z_25_mean': g['z_25'].mean(), 'z_25_std': g['z_25'].std(), 'z_25_gt2_frac': (g['z_25'] > 2).mean(), 'z_25_lt_minus2_frac': (g['z_25'] < -2).mean()})

def summarize_trades(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    out = []
    for product in PRODUCTS:
        g = trades[trades['symbol'] == product].copy()
        if g.empty:
            continue
        out.append({'product': product, 'trade_rows': len(g), 'trade_qty_total': g['quantity'].sum(), 'trade_qty_mean': g['quantity'].mean(), 'trade_price_min': g['price'].min(), 'trade_price_max': g['price'].max(), 'trade_price_mean': g['price'].mean(), 'trade_price_std': g['price'].std(), 'trade_price_median': g['price'].median(), 'most_common_price': g['price'].mode().iloc[0] if not g['price'].mode().empty else np.nan})
    return pd.DataFrame(out)

def classify_product(summary_row: pd.Series) -> str:
    if pd.isna(summary_row['rows']) or summary_row['rows'] == 0:
        return 'unknown'
    if abs(summary_row['slope_per_tick']) < 0.001 and summary_row['mid_std'] < 20:
        return 'stable / market-make'
    if abs(summary_row['slope_per_tick']) > 0.01 and summary_row['mid_range'] > 200:
        return 'drifting / trend-follow or EMA'
    if summary_row['ret_acf_1'] < -0.2:
        return 'mean-reverting / fade short-term moves'
    return 'mixed / inspect manually'

def make_plots(df: pd.DataFrame, trades: pd.DataFrame, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    for product in PRODUCTS:
        g = df[(df['product'] == product) & df['valid_top']].copy().sort_values(['day', 'timestamp'])
        if g.empty:
            continue
        plt.figure(figsize=(14, 5))
        plt.plot(np.arange(len(g)), g['mid'].values)
        plt.title(f'{product} - mid price')
        plt.xlabel('snapshot index')
        plt.ylabel('mid price')
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, f'{product}_mid.png'), dpi=160)
        plt.close()
        plt.figure(figsize=(10, 4))
        plt.hist(g['spread'].dropna().values, bins=40)
        plt.title(f'{product} - spread distribution')
        plt.xlabel('spread')
        plt.ylabel('count')
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, f'{product}_spread_hist.png'), dpi=160)
        plt.close()
        plt.figure(figsize=(10, 4))
        plt.hist(g['ret'].dropna().values, bins=60)
        plt.title(f'{product} - return distribution')
        plt.xlabel('1-tick return')
        plt.ylabel('count')
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, f'{product}_ret_hist.png'), dpi=160)
        plt.close()
        tmp = g[['imbalance', 'fwd_ret_1']].dropna()
        if len(tmp) > 10:
            plt.figure(figsize=(6, 5))
            plt.scatter(tmp['imbalance'], tmp['fwd_ret_1'], s=6, alpha=0.35)
            plt.title(f'{product} - imbalance vs next return')
            plt.xlabel('top-of-book imbalance')
            plt.ylabel('next return')
            plt.tight_layout()
            plt.savefig(os.path.join(out_dir, f'{product}_imbalance_vs_fwdret.png'), dpi=160)
            plt.close()
        tg = trades[trades['symbol'] == product].copy()
        if not tg.empty:
            plt.figure(figsize=(14, 4))
            plt.hist(tg['price'].dropna().values, bins=60)
            plt.title(f'{product} - trade price distribution')
            plt.xlabel('trade price')
            plt.ylabel('count')
            plt.tight_layout()
            plt.savefig(os.path.join(out_dir, f'{product}_trade_price_hist.png'), dpi=160)
            plt.close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', type=str, default='./ROUND_1')
    parser.add_argument('--out-dir', type=str, default='./eda_out')
    args = parser.parse_args()
    prices = clean_prices(load_all_prices(args.data_dir))
    trades = clean_trades(load_all_trades(args.data_dir))
    feat = add_features(prices)
    os.makedirs(args.out_dir, exist_ok=True)
    summary_rows = []
    for product in PRODUCTS:
        summary_rows.append(summarize_product(feat, product))
    summary = pd.DataFrame(summary_rows)
    trade_summary = summarize_trades(trades)
    summary.to_csv(os.path.join(args.out_dir, 'product_summary.csv'), index=False)
    if not trade_summary.empty:
        trade_summary.to_csv(os.path.join(args.out_dir, 'trade_summary.csv'), index=False)
    pd.set_option('display.width', 200)
    pd.set_option('display.max_columns', 200)
    print('\n=== PRODUCT SUMMARY ===')
    print(summary.round(4).to_string(index=False))
    print('\n=== TRADE SUMMARY ===')
    if trade_summary.empty:
        print('No trades found.')
    else:
        print(trade_summary.round(4).to_string(index=False))
    print('\n=== HEURISTIC CLASSIFICATION ===')
    for _, row in summary.iterrows():
        print(f"{row['product']}: {classify_product(row)}")
    print('\n=== PER-DAY SNAPSHOT ===')
    day_table = feat[feat['valid_top']].groupby(['day', 'product']).agg(rows=('mid', 'size'), mid_mean=('mid', 'mean'), mid_std=('mid', 'std'), spread_mean=('spread', 'mean'), ret_std=('ret', 'std'), ret_acf_1=('ret', lambda s: s.dropna().autocorr(1)), slope=('mid', lambda s: np.polyfit(np.arange(len(s)), s.values, 1)[0] if len(s) > 2 else np.nan)).reset_index()
    print(day_table.round(4).to_string(index=False))
    make_plots(feat, trades, args.out_dir)
    print(f'\nSaved CSV summaries and plots to: {args.out_dir}')
if __name__ == '__main__':
    main()