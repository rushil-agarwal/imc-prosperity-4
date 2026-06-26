import sys, os, glob, json, importlib.util, argparse
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import types
_dm = types.ModuleType('datamodel')

class Order:

    def __init__(self, symbol, price, quantity):
        self.symbol = str(symbol)
        self.price = int(price)
        self.quantity = int(quantity)

    def __repr__(self):
        return f'Order({self.symbol}, {self.price}, {self.quantity})'

class OrderDepth:

    def __init__(self):
        self.buy_orders = {}
        self.sell_orders = {}

class Trade:

    def __init__(self, symbol, price, quantity, buyer='', seller=''):
        self.symbol = symbol
        self.price = price
        self.quantity = quantity
        self.buyer = buyer
        self.seller = seller

class TradingState:

    def __init__(self, traderData, timestamp, order_depths, own_trades, market_trades, position, observations):
        self.traderData = traderData
        self.timestamp = timestamp
        self.order_depths = order_depths
        self.own_trades = own_trades
        self.market_trades = market_trades
        self.position = position
        self.observations = observations

class Observation:
    pass
_dm.Order = Order
_dm.OrderDepth = OrderDepth
_dm.Trade = Trade
_dm.TradingState = TradingState
_dm.Observation = Observation
sys.modules['datamodel'] = _dm
PRODUCTS = ['ASH_COATED_OSMIUM', 'INTARIAN_PEPPER_ROOT']
LIMITS = {'ASH_COATED_OSMIUM': 80, 'INTARIAN_PEPPER_ROOT': 80}

def load_trader(path):
    spec = importlib.util.spec_from_file_location('trader_module', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Trader()

def load_day(prices_path, trades_path):
    prices = pd.read_csv(prices_path, sep=';')
    trades = pd.read_csv(trades_path, sep=';')
    trades = trades.rename(columns={'symbol': 'product'})
    return (prices.sort_values(['day', 'timestamp']).reset_index(drop=True), trades)

def run_day(trader, prices_df, trades_df, prev_trader_data=''):
    tss = prices_df[['day', 'timestamp']].drop_duplicates().values
    position = {p: 0 for p in LIMITS}
    cash = {p: 0.0 for p in LIMITS}
    trader_data = prev_trader_data
    pnl_log, pos_log = ([], [])
    for day, ts in tss:
        rows = prices_df[(prices_df['day'] == day) & (prices_df['timestamp'] == ts)]
        ods, mids = ({}, {})
        for _, row in rows.iterrows():
            product = row['product']
            od = OrderDepth()
            for lv in range(1, 4):
                bp = row.get(f'bid_price_{lv}')
                bv = row.get(f'bid_volume_{lv}')
                ap = row.get(f'ask_price_{lv}')
                av = row.get(f'ask_volume_{lv}')
                if pd.notna(bp) and pd.notna(bv) and (float(bp) > 0):
                    od.buy_orders[int(float(bp))] = int(float(bv))
                if pd.notna(ap) and pd.notna(av) and (float(ap) > 0):
                    od.sell_orders[int(float(ap))] = -int(float(av))
            ods[product] = od
            mids[product] = float(row['mid_price'])
        state = TradingState(traderData=trader_data, timestamp=int(ts), order_depths=ods, own_trades={}, market_trades={}, position=dict(position), observations={})
        try:
            result, _, trader_data = trader.run(state)
        except Exception as e:
            print(f'  [ERROR ts={ts}]: {e}')
            continue
        bt = trades_df[trades_df['timestamp'] == ts]
        for product, orders in result.items():
            od = ods.get(product, OrderDepth())
            pbt = bt[bt['product'] == product]
            lim = LIMITS.get(product, 80)
            for order in orders:
                q = order.quantity
                if q > 0:
                    for ask in sorted(od.sell_orders):
                        if ask <= order.price and q > 0:
                            avail = -od.sell_orders[ask]
                            fill = min(avail, q, lim - position[product])
                            if fill > 0:
                                position[product] += fill
                                cash[product] -= fill * ask
                                q -= fill
                elif q < 0:
                    ql = -q
                    for bid in sorted(od.buy_orders, reverse=True):
                        if bid >= order.price and ql > 0:
                            avail = od.buy_orders[bid]
                            fill = min(avail, ql, lim + position[product])
                            if fill > 0:
                                position[product] -= fill
                                cash[product] += fill * bid
                                ql -= fill
        for product in LIMITS:
            mid = mids.get(product, 0.0)
            if mid > 0:
                pnl = cash[product] + position[product] * mid
                pnl_log.append({'ts': int(ts), 'product': product, 'pnl': pnl})
                pos_log.append({'ts': int(ts), 'product': product, 'pos': position[product]})
    df_pnl = pd.DataFrame(pnl_log)
    df_pos = pd.DataFrame(pos_log)
    per_product = {}
    for p in LIMITS:
        if len(df_pnl) == 0 or 'product' not in df_pnl.columns:
            per_product[p] = 0.0
        else:
            sub = df_pnl[df_pnl['product'] == p]
            per_product[p] = sub['pnl'].iloc[-1] if len(sub) else 0.0
    total_series = df_pnl.groupby('ts')['pnl'].sum() if len(df_pnl) else pd.Series(dtype=float)
    return (df_pnl, df_pos, total_series, per_product, trader_data)

def risk_metrics(total_series):
    if len(total_series) < 2:
        return {'sharpe': 0, 'max_drawdown': 0, 'calmar': 0}
    diffs = total_series.diff().dropna()
    sharpe = diffs.mean() / diffs.std() * np.sqrt(len(diffs)) if diffs.std() > 0 else 0
    dd = (total_series - total_series.cummax()).min()
    calmar = total_series.iloc[-1] / abs(dd) if dd < 0 else float('inf')
    return {'sharpe': sharpe, 'max_drawdown': dd, 'calmar': calmar}

def monte_carlo(trader_path, prices_df, trades_df, n=50):
    print(f'\nMonte Carlo: {n} scenarios × 3 types = {3 * n} total')
    results = []
    for scenario_type, trend_mult, reverse in [('normal', 1.0, False), ('stronger', 1.5, False), ('reversed', 1.0, True)]:
        pnls = []
        for seed in range(n):
            np.random.seed(seed)
            p2, t2 = perturb(prices_df, trades_df, trend_mult, reverse, noise_std=3.0)
            trader = load_trader(trader_path)
            _, _, series, per_p, _ = run_day(trader, p2, t2)
            pnl = series.iloc[-1] if len(series) else 0
            pnls.append(pnl)
        arr = np.array(pnls)
        print(f'  {scenario_type:<10}: median={np.median(arr):>9,.0f}  5th_pct={np.percentile(arr, 5):>9,.0f}  worst={arr.min():>9,.0f}  best={arr.max():>9,.0f}  p(>0)={np.mean(arr > 0) * 100:.0f}%')
        results.append({'type': scenario_type, 'pnls': pnls})
    return results

def perturb(prices_df, trades_df, trend_mult, reverse, noise_std=3.0):
    p2 = prices_df.copy()
    t2 = trades_df.copy()
    for product in p2['product'].unique():
        mask = p2['product'] == product
        orig = p2.loc[mask, 'mid_price'].copy()
        valid = orig[orig > 0]
        if len(valid) < 2:
            continue
        x = np.arange(len(valid))
        slope, intercept = np.polyfit(x, valid.values, 1)
        s2 = slope * trend_mult * (-1 if reverse else 1)
        resid = valid.values - (slope * x + intercept)
        noise = np.random.normal(0, noise_std, len(valid))
        new = np.maximum(s2 * x + intercept + resid + noise, intercept * 0.5)
        drift = new - valid.values
        idx_list = p2.index[mask & (orig > 0)].tolist()
        for i, idx in enumerate(idx_list):
            d = drift[i]
            p2.at[idx, 'mid_price'] = round(new[i], 1)
            for col in ['bid_price_1', 'bid_price_2', 'bid_price_3', 'ask_price_1', 'ask_price_2', 'ask_price_3']:
                v = p2.at[idx, col]
                if pd.notna(v) and float(v) > 0:
                    p2.at[idx, col] = round(float(v) + d)
        tmask = t2['product'] == product
        if tmask.any():
            t2.loc[tmask, 'price'] += np.random.normal(0, noise_std, tmask.sum())
    return (p2, t2)

def plot(all_days_pnl, all_days_pos, mc_results, label, save_path):
    n_rows = 3 + (1 if mc_results else 0)
    fig, axes = plt.subplots(n_rows, 1, figsize=(14, 4 * n_rows))
    fig.suptitle(f'Round 1 Backtest — {label}', fontsize=13, fontweight='bold')
    colors = {'ASH_COATED_OSMIUM': 'steelblue', 'INTARIAN_PEPPER_ROOT': 'tomato'}
    ax = axes[0]
    for product in LIMITS:
        sub = all_days_pnl[all_days_pnl['product'] == product]
        ax.plot(range(len(sub)), sub['pnl'].values, label=product, color=colors.get(product, 'grey'), lw=0.8)
    total = all_days_pnl.groupby(all_days_pnl.index // len(LIMITS))['pnl'].sum()
    ax.plot(range(len(total)), total.values, label='Total', color='green', lw=1.5, ls='--')
    ax.axhline(0, color='black', lw=0.5)
    ax.set_title('PnL per product')
    ax.legend(fontsize=8)
    ax.set_ylabel('XIRECs')
    ax = axes[1]
    ts_series = all_days_pnl.groupby('ts')['pnl'].sum()
    if len(ts_series):
        dd = ts_series - ts_series.cummax()
        ax.fill_between(range(len(dd)), dd.values, 0, color='red', alpha=0.4)
    ax.set_title('Drawdown')
    ax.set_ylabel('XIRECs')
    ax = axes[2]
    for product in LIMITS:
        sub = all_days_pos[all_days_pos['product'] == product]
        ax.plot(range(len(sub)), sub['pos'].values, label=product, color=colors.get(product, 'grey'), lw=0.7)
    ax.axhline(0, color='black', lw=0.5)
    ax.axhline(80, color='grey', lw=0.5, ls='--')
    ax.axhline(-80, color='grey', lw=0.5, ls='--')
    ax.set_title('Position')
    ax.legend(fontsize=8)
    ax.set_ylabel('Units')
    if mc_results:
        ax = axes[3]
        mc_colors = {'normal': 'steelblue', 'stronger': 'green', 'reversed': 'red'}
        for r in mc_results:
            ax.hist(r['pnls'], bins=15, alpha=0.5, label=r['type'], color=mc_colors.get(r['type'], 'grey'))
        ax.axvline(0, color='black', lw=1.5, ls='--', label='break-even')
        ax.set_title('Monte Carlo Distribution')
        ax.set_xlabel('PnL')
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(save_path, dpi=120, bbox_inches='tight')
    plt.close()
    print(f'Chart saved: {save_path}')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--trader', default='trader.py')
    parser.add_argument('--days', nargs='*', type=int, default=None, help='Day numbers to include (e.g. --days 0 1 2)')
    parser.add_argument('--data-dir', default='/ROUND1/', help='Folder with CSV files')
    parser.add_argument('--monte-carlo', action='store_true', help='Run MC stress test')
    parser.add_argument('--mc-n', type=int, default=30, help='MC scenarios per type')
    args = parser.parse_args()
    price_files = sorted(glob.glob(os.path.join(args.data_dir, 'prices_round_*_day_*.csv')))
    if not price_files:
        price_files = sorted(glob.glob('prices_round_*_day_*.csv'))
    if args.days is not None:
        filtered = []
        for f in price_files:
            base = os.path.basename(f)
            for d in args.days:
                if f'day_{d}.csv' in base or f'day_{d}_' in base:
                    filtered.append(f)
                    break
        price_files = filtered if filtered else price_files
    if not price_files:
        print('No CSV files found. Put prices_round_X_day_Y.csv in same folder as this script.')
        sys.exit(1)
    print(f'Files found: {[os.path.basename(f) for f in price_files]}')
    all_days_pnl = []
    all_days_pos = []
    trader_data = ''
    total_pnl = 0.0
    per_product_total = {p: 0.0 for p in LIMITS}
    trader = load_trader(args.trader)
    label = os.path.basename(args.trader).replace('.py', '')
    print(f"\n{'Day':<10} {'ASH':>12} {'PEPPER':>12} {'TOTAL':>12}  Sharpe   MaxDD")
    print('-' * 70)
    for pf in price_files:
        tf = pf.replace('prices_', 'trades_')
        if not os.path.exists(tf):
            print(f'  Missing trades file for {pf}, skipping')
            continue
        day_tag = os.path.basename(pf).replace('.csv', '').split('day_')[-1]
        prices_df, trades_df = load_day(pf, tf)
        df_pnl, df_pos, series, per_p, trader_data = run_day(trader, prices_df, trades_df, trader_data)
        rm = risk_metrics(series)
        day_total = series.iloc[-1] if len(series) else 0
        print(f"  day_{day_tag:<6} {per_p.get('ASH_COATED_OSMIUM', 0):>12,.0f} {per_p.get('INTARIAN_PEPPER_ROOT', 0):>12,.0f} {day_total:>12,.0f}  {rm['sharpe']:>6.2f}  {rm['max_drawdown']:>10,.0f}")
        all_days_pnl.append(df_pnl)
        all_days_pos.append(df_pos)
        total_pnl += day_total
        for p in LIMITS:
            per_product_total[p] += per_p.get(p, 0)
    print('-' * 70)
    print(f"  {'TOTAL':<10} {per_product_total.get('ASH_COATED_OSMIUM', 0):>12,.0f} {per_product_total.get('INTARIAN_PEPPER_ROOT', 0):>12,.0f} {total_pnl:>12,.0f}")
    if not all_days_pnl:
        print('No data processed.')
        return
    combined_pnl = pd.concat(all_days_pnl, ignore_index=True)
    combined_pos = pd.concat(all_days_pos, ignore_index=True)
    mc_results = None
    if args.monte_carlo:
        pf = price_files[0]
        tf = pf.replace('prices_', 'trades_')
        prices_df, trades_df = load_day(pf, tf)
        mc_results = monte_carlo(args.trader, prices_df, trades_df, n=args.mc_n)
    out_path = f'backtest_{label}.png'
    plot(combined_pnl, combined_pos, mc_results, label, out_path)
    print(f'\nDone. Plot: {out_path}')
if __name__ == '__main__':
    main()