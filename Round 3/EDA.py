import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib.ticker import MaxNLocator
import warnings, os, json
warnings.filterwarnings('ignore')
DATA_DIR = './ROUND_3/'
PLOT_DIR = './plots'
os.makedirs(PLOT_DIR, exist_ok=True)
DAYS = [0, 1, 2]
VOUCHERS = ['VEV_4000', 'VEV_4500', 'VEV_5000', 'VEV_5100', 'VEV_5200', 'VEV_5300', 'VEV_5400', 'VEV_5500', 'VEV_6000', 'VEV_6500']
STRIKES = {v: int(v.split('_')[1]) for v in VOUCHERS}
HIST_TTE = {0: 8, 1: 7, 2: 6}

def load_prices():
    frames = []
    for d in DAYS:
        df = pd.read_csv(f'{DATA_DIR}/prices_round_3_day_{d}.csv', sep=';')
        df['day'] = d
        frames.append(df)
    return pd.concat(frames, ignore_index=True)

def load_trades():
    frames = []
    for d in DAYS:
        df = pd.read_csv(f'{DATA_DIR}/trades_round_3_day_{d}.csv', sep=';')
        df['day'] = d
        frames.append(df)
    return pd.concat(frames, ignore_index=True)
prices_all = load_prices()
trades_all = load_trades()
print(f'Prices rows: {len(prices_all):,}  |  Trades rows: {len(trades_all):,}')
print(f"Products: {sorted(prices_all['product'].unique())}\n")

def get_px(product):
    return prices_all[prices_all['product'] == product].copy().sort_values(['day', 'timestamp'])

def get_tr(product):
    return trades_all[trades_all['symbol'] == product].copy().sort_values(['day', 'timestamp'])
TICKS_PER_DAY = 1000000

def add_global_t(df):
    df = df.copy()
    df['gt'] = df['day'] * TICKS_PER_DAY + df['timestamp']
    return df
print('=' * 60)
print('SECTION 1 — HYDROGEL_PACK')
print('=' * 60)
hp = add_global_t(get_px('HYDROGEL_PACK'))
hp_tr = add_global_t(get_tr('HYDROGEL_PACK'))
hp['spread'] = hp['ask_price_1'] - hp['bid_price_1']
hp['mid_ret'] = hp['mid_price'].pct_change()
for d in DAYS:
    sub = hp[hp['day'] == d]
    print(f"  Day {d} | ticks={len(sub):,} | mid μ={sub['mid_price'].mean():.2f}  σ={sub['mid_price'].std():.4f}  min={sub['mid_price'].min():.2f}  max={sub['mid_price'].max():.2f}  spread μ={sub['spread'].mean():.3f}")
fig, axes = plt.subplots(3, 1, figsize=(16, 10), sharex=False)
fig.suptitle('HYDROGEL_PACK — Full Overview (3 Days)', fontsize=14, fontweight='bold')
colors = ['steelblue', 'tomato', 'seagreen']
for d in DAYS:
    sub = hp[hp['day'] == d]
    ax = axes[d]
    ax.plot(sub['timestamp'], sub['mid_price'], color=colors[d], lw=0.8, label='Mid')
    ax.fill_between(sub['timestamp'], sub['bid_price_1'], sub['ask_price_1'], alpha=0.25, color=colors[d], label='Bid/Ask')
    ax.set_title(f'Day {d}', fontsize=11)
    ax.set_ylabel('Price')
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/hp_01_price_overview.png', dpi=150)
plt.close()
print('  → Saved hp_01_price_overview.png')
fig, axes = plt.subplots(1, 3, figsize=(16, 4))
fig.suptitle('HYDROGEL_PACK — Spread Distribution & Returns', fontsize=13, fontweight='bold')
for d in DAYS:
    sub = hp[hp['day'] == d]
    axes[d].hist(sub['spread'].dropna(), bins=40, color=colors[d], edgecolor='white', alpha=0.8)
    axes[d].set_title(f'Day {d}  Spread Distribution')
    axes[d].set_xlabel('Spread')
    axes[d].set_ylabel('Count')
    axes[d].axvline(sub['spread'].mean(), color='black', ls='--', label=f"μ={sub['spread'].mean():.2f}")
    axes[d].legend()
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/hp_02_spread_dist.png', dpi=150)
plt.close()
print('  → Saved hp_02_spread_dist.png')
from pandas.plotting import autocorrelation_plot
fig, axes = plt.subplots(2, 3, figsize=(16, 8))
fig.suptitle('HYDROGEL_PACK — Mean Reversion Diagnostics', fontsize=13, fontweight='bold')
for d in DAYS:
    sub = hp[hp['day'] == d].copy()
    roll_mean = sub['mid_price'].rolling(200).mean()
    roll_std = sub['mid_price'].rolling(200).std()
    zscore = (sub['mid_price'] - roll_mean) / roll_std
    axes[0, d].plot(sub['timestamp'], zscore, color=colors[d], lw=0.6)
    axes[0, d].axhline(0, color='black', ls='--')
    axes[0, d].axhline(2, color='red', ls=':', alpha=0.7)
    axes[0, d].axhline(-2, color='red', ls=':', alpha=0.7)
    axes[0, d].set_title(f'Day {d}  Rolling Z-Score (window=200)')
    axes[0, d].set_ylabel('Z-Score')
    axes[0, d].grid(True, alpha=0.3)
    rets = sub['mid_price'].diff().dropna()
    lags = range(1, 21)
    acf_vals = [rets.autocorr(lag=l) for l in lags]
    axes[1, d].bar(lags, acf_vals, color=colors[d], alpha=0.7)
    axes[1, d].axhline(0, color='black')
    axes[1, d].axhline(1.96 / np.sqrt(len(rets)), color='red', ls='--', alpha=0.7)
    axes[1, d].axhline(-1.96 / np.sqrt(len(rets)), color='red', ls='--', alpha=0.7)
    axes[1, d].set_title(f'Day {d}  Mid Diff ACF')
    axes[1, d].set_xlabel('Lag')
    axes[1, d].set_ylabel('ACF')
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/hp_03_mean_reversion.png', dpi=150)
plt.close()
print('  → Saved hp_03_mean_reversion.png')
print('\n  HYDROGEL_PACK — Fair Value candidates:')
for d in DAYS:
    sub = hp[hp['day'] == d]
    print(f"    Day {d}: median={sub['mid_price'].median():.2f}  mean={sub['mid_price'].mean():.2f}  VWAP={sub['mid_price'].mean():.2f}")
print('\n' + '=' * 60)
print('SECTION 2 — VELVETFRUIT_EXTRACT (VE)')
print('=' * 60)
ve = add_global_t(get_px('VELVETFRUIT_EXTRACT'))
ve_tr = add_global_t(get_tr('VELVETFRUIT_EXTRACT'))
ve['spread'] = ve['ask_price_1'] - ve['bid_price_1']
for d in DAYS:
    sub = ve[ve['day'] == d]
    print(f"  Day {d} | ticks={len(sub):,} | mid μ={sub['mid_price'].mean():.2f}  σ={sub['mid_price'].std():.4f}  min={sub['mid_price'].min():.2f}  max={sub['mid_price'].max():.2f}  spread μ={sub['spread'].mean():.3f}")
fig, axes = plt.subplots(3, 1, figsize=(16, 10), sharex=False)
fig.suptitle('VELVETFRUIT_EXTRACT — Full Overview (3 Days)', fontsize=14, fontweight='bold')
for d in DAYS:
    sub = ve[ve['day'] == d]
    ax = axes[d]
    ax.plot(sub['timestamp'], sub['mid_price'], color=colors[d], lw=0.8, label='Mid')
    ax.fill_between(sub['timestamp'], sub['bid_price_1'], sub['ask_price_1'], alpha=0.25, color=colors[d], label='Bid/Ask')
    ax.set_title(f'Day {d}', fontsize=11)
    ax.set_ylabel('Price')
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/ve_01_price_overview.png', dpi=150)
plt.close()
print('  → Saved ve_01_price_overview.png')
fig, axes = plt.subplots(2, 3, figsize=(16, 8))
fig.suptitle('VELVETFRUIT_EXTRACT — Mean Reversion Diagnostics', fontsize=13, fontweight='bold')
for d in DAYS:
    sub = ve[ve['day'] == d].copy()
    roll_mean = sub['mid_price'].rolling(200).mean()
    roll_std = sub['mid_price'].rolling(200).std()
    zscore = (sub['mid_price'] - roll_mean) / roll_std
    axes[0, d].plot(sub['timestamp'], zscore, color=colors[d], lw=0.6)
    axes[0, d].axhline(0, color='black', ls='--')
    axes[0, d].axhline(2, color='red', ls=':', alpha=0.7)
    axes[0, d].axhline(-2, color='red', ls=':', alpha=0.7)
    axes[0, d].set_title(f'Day {d}  Rolling Z-Score (w=200)')
    axes[0, d].set_ylabel('Z-Score')
    axes[0, d].grid(True, alpha=0.3)
    rets = sub['mid_price'].diff().dropna()
    lags = range(1, 21)
    acf_vals = [rets.autocorr(lag=l) for l in lags]
    axes[1, d].bar(lags, acf_vals, color=colors[d], alpha=0.7)
    axes[1, d].axhline(0, color='black')
    axes[1, d].axhline(1.96 / np.sqrt(len(rets)), color='red', ls='--', alpha=0.7)
    axes[1, d].axhline(-1.96 / np.sqrt(len(rets)), color='red', ls='--', alpha=0.7)
    axes[1, d].set_title(f'Day {d}  Mid Diff ACF')
    axes[1, d].set_xlabel('Lag')
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/ve_02_mean_reversion.png', dpi=150)
plt.close()
print('  → Saved ve_02_mean_reversion.png')
print('\n  VELVETFRUIT_EXTRACT — Volatility/Drift:')
for d in DAYS:
    sub = ve[ve['day'] == d].copy()
    rets = sub['mid_price'].diff().dropna()
    drift = rets.mean()
    vol = rets.std()
    print(f'    Day {d}: drift/tick={drift:.4f}  vol/tick={vol:.4f}  ann_vol_proxy={vol * np.sqrt(10000):.2f}')
print('\n' + '=' * 60)
print('SECTION 3 — VELVETFRUIT_EXTRACT VOUCHERS (Options)')
print('=' * 60)
vev_data = {}
for v in VOUCHERS:
    vev_data[v] = {}
    for d in DAYS:
        sub = prices_all[(prices_all['product'] == v) & (prices_all['day'] == d)].copy()
        sub = sub.sort_values('timestamp')
        vev_data[v][d] = sub
fig, axes = plt.subplots(2, 5, figsize=(20, 8))
fig.suptitle('All Vouchers — Mid Price Across All Days', fontsize=14, fontweight='bold')
axes = axes.flatten()
for i, v in enumerate(VOUCHERS):
    ax = axes[i]
    for d in DAYS:
        sub = vev_data[v][d]
        ax.plot(sub['timestamp'], sub['mid_price'], color=colors[d], lw=0.7, label=f'Day {d}', alpha=0.9)
    ax.set_title(f'{v}  (K={STRIKES[v]})', fontsize=9)
    ax.set_xlabel('Timestamp', fontsize=7)
    ax.set_ylabel('Mid Price', fontsize=7)
    ax.grid(True, alpha=0.3)
    if i == 0:
        ax.legend(fontsize=7)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/vev_01_all_mid_prices.png', dpi=150)
plt.close()
print('  → Saved vev_01_all_mid_prices.png')
from scipy.stats import norm
from scipy.optimize import brentq

def bs_call(S, K, T, r, sigma):
    if T <= 0:
        return max(S - K, 0.0)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)

def bs_delta(S, K, T, r, sigma):
    if T <= 0:
        return 1.0 if S > K else 0.0
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    return norm.cdf(d1)

def implied_vol(C_mkt, S, K, T, r=0.0, lo=1e-06, hi=10.0):
    try:
        intrinsic = max(S - K, 0.0)
        if C_mkt <= intrinsic + 0.0001:
            return np.nan
        f = lambda s: bs_call(S, K, T, r, s) - C_mkt
        if f(lo) * f(hi) > 0:
            return np.nan
        return brentq(f, lo, hi)
    except:
        return np.nan

def tte_years(hist_day):
    return HIST_TTE[hist_day] / 252.0
print('\n  Computing Implied Volatility surface (sampling every 10 ticks)...')
iv_records = []
for d in DAYS:
    ve_sub = ve[ve['day'] == d].set_index('timestamp')['mid_price']
    T = tte_years(d)
    for v in VOUCHERS:
        K = STRIKES[v]
        sub = vev_data[v][d]
        sub_s = sub.set_index('timestamp')
        for ts, row in sub_s.iloc[::10].iterrows():
            C = row['mid_price']
            idx = ve_sub.index.get_indexer([ts], method='nearest')[0]
            S = ve_sub.iloc[idx]
            iv = implied_vol(C, S, K, T)
            theo = bs_call(S, K, T, 0.0, 0.3)
            iv_records.append({'day': d, 'timestamp': ts, 'voucher': v, 'strike': K, 'mid': C, 'S': S, 'T': T, 'iv': iv, 'bs_30': theo, 'moneyness': S - K})
iv_df = pd.DataFrame(iv_records)
print(f"  IV records: {len(iv_df):,}  |  Valid IVs: {iv_df['iv'].notna().sum():,}")
print('\n  Implied Volatility by Voucher (median IV per day):')
header = f"  {'Voucher':<18} {'K':>6}" + ''.join((f'  Day{d:} IV' for d in DAYS))
print(header)
for v in VOUCHERS:
    K = STRIKES[v]
    row = f'  {v:<18} {K:>6}'
    for d in DAYS:
        sub = iv_df[(iv_df['voucher'] == v) & (iv_df['day'] == d)]
        med = sub['iv'].median()
        row += f'  {med:>7.4f}' if not np.isnan(med) else f"  {'N/A':>7}"
    print(row)
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
fig.suptitle('Implied Volatility Smile — by Day', fontsize=13, fontweight='bold')
for d in DAYS:
    ax = axes[d]
    sub = iv_df[iv_df['day'] == d]
    for ts_grp, grp in sub.groupby(sub['timestamp'] // 50000):
        valid = grp.dropna(subset=['iv'])
        if len(valid) > 3:
            ax.plot(valid['strike'], valid['iv'], 'o-', alpha=0.08, color=colors[d], markersize=2)
    med_smile = sub.groupby('strike')['iv'].median().reset_index()
    ax.plot(med_smile['strike'], med_smile['iv'], 'k-o', lw=2, markersize=5, label='Median IV', zorder=5)
    ax.set_title(f'Day {d}  (TTE={HIST_TTE[d]}d)', fontsize=11)
    ax.set_xlabel('Strike')
    ax.set_ylabel('Implied Vol')
    ax.grid(True, alpha=0.3)
    ax.legend()
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/vev_02_iv_smile.png', dpi=150)
plt.close()
print('  → Saved vev_02_iv_smile.png')
fig, axes = plt.subplots(2, 5, figsize=(20, 8))
fig.suptitle('Voucher Market Price vs Black-Scholes (30% vol) — All Days', fontsize=13, fontweight='bold')
axes = axes.flatten()
for i, v in enumerate(VOUCHERS):
    ax = axes[i]
    for d in DAYS:
        sub = iv_df[(iv_df['voucher'] == v) & (iv_df['day'] == d)].dropna(subset=['iv'])
        if len(sub) == 0:
            continue
        ax.plot(sub['timestamp'], sub['mid'] - sub['bs_30'], color=colors[d], lw=0.6, label=f'Day {d}', alpha=0.8)
    ax.axhline(0, color='black', ls='--', lw=0.8)
    ax.set_title(f'{v}', fontsize=9)
    ax.set_xlabel('Timestamp', fontsize=7)
    ax.set_ylabel('Market − BS(30%)', fontsize=7)
    ax.grid(True, alpha=0.3)
    if i == 0:
        ax.legend(fontsize=7)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/vev_03_mispricing_vs_bs30.png', dpi=150)
plt.close()
print('  → Saved vev_03_mispricing_vs_bs30.png')
fig, ax = plt.subplots(figsize=(16, 4))
fig.suptitle('VELVETFRUIT_EXTRACT — Price Across 3 Days (Combined)', fontsize=13)
for d in DAYS:
    sub = ve[ve['day'] == d]
    ax.plot(sub['timestamp'] + d * TICKS_PER_DAY, sub['mid_price'], color=colors[d], lw=0.7, label=f'Day {d}')
    for t in [0, 200000, 400000, 600000, 800000]:
        ax.axvline(d * TICKS_PER_DAY + t, color='grey', lw=0.3, alpha=0.4)
ax.set_xlabel('Global Timestamp')
ax.set_ylabel('VE Mid Price')
ax.legend()
ax.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/ve_03_combined.png', dpi=150)
plt.close()
print('  → Saved ve_03_combined.png')
spread_summary = {}
for v in VOUCHERS:
    spread_summary[v] = {}
    for d in DAYS:
        sub = vev_data[v][d]
        sp = (sub['ask_price_1'] - sub['bid_price_1']).median()
        spread_summary[v][d] = sp
spread_matrix = pd.DataFrame(spread_summary).T
spread_matrix = pd.DataFrame({v: [spread_summary[v][d] for d in DAYS] for v in VOUCHERS}, index=DAYS)
fig, ax = plt.subplots(figsize=(14, 4))
im = ax.imshow(spread_matrix.values.astype(float), aspect='auto', cmap='YlOrRd')
ax.set_xticks(range(len(VOUCHERS)))
ax.set_xticklabels(VOUCHERS, rotation=45, ha='right', fontsize=8)
ax.set_yticks(range(len(DAYS)))
ax.set_yticklabels([f'Day {d}' for d in DAYS])
for i in range(len(DAYS)):
    for j in range(len(VOUCHERS)):
        val = spread_matrix.values[i, j]
        ax.text(j, i, f'{val:.1f}', ha='center', va='center', fontsize=8, color='black' if val < 10 else 'white')
plt.colorbar(im, ax=ax, label='Median Bid-Ask Spread')
ax.set_title('Voucher Bid-Ask Spread Heatmap (Median per Day)', fontsize=12)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/vev_04_spread_heatmap.png', dpi=150)
plt.close()
print('  → Saved vev_04_spread_heatmap.png')
print('\n  Average VE mid price by day (for ATM identification):')
for d in DAYS:
    sub = ve[ve['day'] == d]
    print(f"    Day {d}: VE mean={sub['mid_price'].mean():.1f}")
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
fig.suptitle('Option Value vs Moneyness (S−K) — by Day', fontsize=13, fontweight='bold')
for d in DAYS:
    ax = axes[d]
    T = tte_years(d)
    ve_mean = ve[ve['day'] == d]['mid_price'].mean()
    results = []
    for v in VOUCHERS:
        K = STRIKES[v]
        sub = vev_data[v][d]
        if len(sub) == 0:
            continue
        mid_last = sub['mid_price'].iloc[-1]
        mid_first = sub['mid_price'].iloc[0]
        mid_med = sub['mid_price'].median()
        intrinsic = max(ve_mean - K, 0.0)
        bs_val = bs_call(ve_mean, K, T, 0.0, 0.3)
        results.append({'voucher': v, 'K': K, 'mid_med': mid_med, 'intrinsic': intrinsic, 'bs30': bs_val, 'moneyness': ve_mean - K})
    res_df = pd.DataFrame(results).sort_values('moneyness')
    ax.plot(res_df['moneyness'], res_df['mid_med'], 'o-', color=colors[d], lw=2, markersize=7, label='Market (median)')
    ax.plot(res_df['moneyness'], res_df['bs30'], 's--', color='purple', lw=1.5, markersize=5, label='BS(σ=30%)')
    ax.plot(res_df['moneyness'], res_df['intrinsic'], '^:', color='grey', lw=1.5, markersize=5, label='Intrinsic')
    ax.set_title(f'Day {d}  TTE={HIST_TTE[d]}d  VE≈{ve_mean:.0f}', fontsize=11)
    ax.set_xlabel('Moneyness  S − K')
    ax.set_ylabel('Option Price')
    ax.axvline(0, color='black', ls='--', lw=0.8)
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/vev_05_value_vs_moneyness.png', dpi=150)
plt.close()
print('  → Saved vev_05_value_vs_moneyness.png')
fig, axes = plt.subplots(1, 3, figsize=(15, 4))
fig.suptitle('VELVETFRUIT_EXTRACT — Price Distribution per Day', fontsize=12)
for d in DAYS:
    sub = ve[ve['day'] == d]['mid_price']
    axes[d].hist(sub, bins=60, color=colors[d], edgecolor='white', alpha=0.8)
    axes[d].axvline(sub.mean(), color='black', ls='--', label=f'μ={sub.mean():.1f}')
    axes[d].axvline(sub.median(), color='red', ls=':', label=f'med={sub.median():.1f}')
    axes[d].set_title(f'Day {d}')
    axes[d].legend(fontsize=8)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/ve_04_dist.png', dpi=150)
plt.close()
print('  → Saved ve_04_dist.png')
fig, axes = plt.subplots(2, 3, figsize=(18, 8))
fig.suptitle('Trade Activity — HYDROGEL_PACK & VELVETFRUIT_EXTRACT', fontsize=13, fontweight='bold')
for d in DAYS:
    sub_hp = hp_tr[hp_tr['day'] == d]
    axes[0, d].scatter(sub_hp['timestamp'], sub_hp['price'], s=sub_hp['quantity'] * 2, alpha=0.3, color=colors[d])
    hp_day = hp[hp['day'] == d]
    axes[0, d].plot(hp_day['timestamp'], hp_day['mid_price'], color='black', lw=0.6, alpha=0.6, label='Mid')
    axes[0, d].set_title(f'HP Trades Day {d}')
    axes[0, d].set_ylabel('Price')
    axes[0, d].legend(fontsize=7)
    axes[0, d].grid(True, alpha=0.3)
    sub_ve = ve_tr[ve_tr['day'] == d]
    axes[1, d].scatter(sub_ve['timestamp'], sub_ve['price'], s=sub_ve['quantity'] * 2, alpha=0.3, color=colors[d])
    ve_day = ve[ve['day'] == d]
    axes[1, d].plot(ve_day['timestamp'], ve_day['mid_price'], color='black', lw=0.6, alpha=0.6, label='Mid')
    axes[1, d].set_title(f'VE Trades Day {d}')
    axes[1, d].set_ylabel('Price')
    axes[1, d].legend(fontsize=7)
    axes[1, d].grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/trades_01_activity.png', dpi=150)
plt.close()
print('  → Saved trades_01_activity.png')
vev_tr_all = []
for v in VOUCHERS:
    sub = trades_all[trades_all['symbol'] == v].copy()
    vev_tr_all.append(sub)
vev_tr_df = pd.concat(vev_tr_all, ignore_index=True)
vol_by_day = vev_tr_df.groupby(['day', 'symbol'])['quantity'].sum().unstack(fill_value=0)
vol_by_day = vol_by_day.reindex(columns=VOUCHERS, fill_value=0)
fig, ax = plt.subplots(figsize=(14, 5))
x = np.arange(len(VOUCHERS))
width = 0.25
for i, d in enumerate(DAYS):
    row = vol_by_day.loc[d] if d in vol_by_day.index else pd.Series(0, index=VOUCHERS)
    ax.bar(x + i * width, row.values, width, label=f'Day {d}', color=colors[d], alpha=0.8)
ax.set_xticks(x + width)
ax.set_xticklabels(VOUCHERS, rotation=45, ha='right')
ax.set_ylabel('Total Trade Volume')
ax.set_title('Voucher Trade Volume by Day')
ax.legend()
ax.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig(f'{PLOT_DIR}/vev_06_trade_volumes.png', dpi=150)
plt.close()
print('  → Saved vev_06_trade_volumes.png')
print('\n' + '=' * 60)
print('SECTION 4 — KEY METRIC SUMMARY')
print('=' * 60)
print('\n── HYDROGEL_PACK ──')
for d in DAYS:
    sub = hp[hp['day'] == d]
    rets = sub['mid_price'].diff().dropna()
    print(f"  Day {d}: mean={sub['mid_price'].mean():.4f}  σ={sub['mid_price'].std():.4f}  spread_med={sub['spread'].median():.3f}  tick_vol={rets.std():.5f}  hurst_proxy={rets.autocorr(1):.4f}  n_trades={len(hp_tr[hp_tr['day'] == d])}")
print('\n── VELVETFRUIT_EXTRACT ──')
for d in DAYS:
    sub = ve[ve['day'] == d]
    rets = sub['mid_price'].diff().dropna()
    print(f"  Day {d}: mean={sub['mid_price'].mean():.4f}  σ={sub['mid_price'].std():.4f}  spread_med={sub['spread'].median():.3f}  tick_vol={rets.std():.5f}  drift/tick={rets.mean():.5f}  n_trades={len(ve_tr[ve_tr['day'] == d])}")
print('\n── VOUCHER SUMMARY ──')
print(f"  {'Voucher':<18} {'K':>6} {'TTE(sim)':>10}  Day0_med  Day1_med  Day2_med  ITM_D0?")
ve_day0_mean = ve[ve['day'] == 0]['mid_price'].mean()
for v in VOUCHERS:
    K = STRIKES[v]
    meds = []
    for d in DAYS:
        sub = vev_data[v][d]
        meds.append(sub['mid_price'].median() if len(sub) > 0 else float('nan'))
    itm = 'ITM' if ve_day0_mean > K else 'OTM'
    print(f"  {v:<18} {K:>6} {'5d (sim)':>10}  {meds[0]:>8.2f}  {meds[1]:>8.2f}  {meds[2]:>8.2f}  {itm}")
print('\n── VE Price vs Strikes context ──')
for d in DAYS:
    mean_ve = ve[ve['day'] == d]['mid_price'].mean()
    print(f'  Day {d}: VE mean = {mean_ve:.1f}')
print('\n\n✓ All plots saved to:', PLOT_DIR)
print('  hp_01_price_overview.png       — HP bid/ask/mid per day')
print('  hp_02_spread_dist.png          — HP spread histograms')
print('  hp_03_mean_reversion.png       — HP z-score & ACF')
print('  ve_01_price_overview.png       — VE bid/ask/mid per day')
print('  ve_02_mean_reversion.png       — VE z-score & ACF')
print('  ve_03_combined.png             — VE 3-day combined')
print('  ve_04_dist.png                 — VE price distribution')
print('  vev_01_all_mid_prices.png      — All vouchers mid price')
print('  vev_02_iv_smile.png            — Implied vol smile')
print('  vev_03_mispricing_vs_bs30.png  — Market vs BS(30%)')
print('  vev_04_spread_heatmap.png      — Voucher spread heatmap')
print('  vev_05_value_vs_moneyness.png  — Option value vs moneyness')
print('  vev_06_trade_volumes.png       — Trade volumes by voucher')
print('  trades_01_activity.png         — Trade scatter HP & VE')