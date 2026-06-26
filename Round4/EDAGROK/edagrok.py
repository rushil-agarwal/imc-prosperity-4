import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')
sns.set_style('whitegrid')
plt.rcParams['figure.figsize'] = (15, 8)
print('=== ROUND 4 FULL EDA PIPELINE ===\n')

def load_trades():
    files = ['./ROUND_4/trades_round_4_day_1.csv', './ROUND_4/trades_round_4_day_2.csv', './ROUND_4/trades_round_4_day_3.csv']
    trades_list = []
    for f in files:
        path = Path(f) if Path(f).exists() else Path('/home/workdir/attachments') / f
        df = pd.read_csv(path, sep=';')
        day = int(f.split('_day_')[-1].split('.')[0])
        df['day'] = day
        trades_list.append(df)
    trades = pd.concat(trades_list, ignore_index=True)
    trades['timestamp'] = pd.to_numeric(trades['timestamp'])
    trades = trades.sort_values(['day', 'timestamp']).reset_index(drop=True)
    return trades

def load_prices(day):
    path = f'./ROUND_4/prices_round_4_day_{day}.csv'
    if not Path(path).exists():
        path = Path('/home/workdir/attachments') / path
    prices = pd.read_csv(path, sep=';')
    prices['timestamp'] = pd.to_numeric(prices['timestamp'])
    prices = prices.sort_values('timestamp').reset_index(drop=True)
    return prices
trades = load_trades()
print(f"Loaded {len(trades):,} trades across {trades['day'].nunique()} days")
print(f"Bots: {sorted(set(trades['buyer'].unique()) | set(trades['seller'].unique()))}")
print(f"Symbols: {sorted(trades['symbol'].unique())}\n")
print('=== 1. BOT-LEVEL ACTIVITY ===')
bots = sorted(set(trades['buyer'].unique()) | set(trades['seller'].unique()))
bot_stats = []
for bot in bots:
    buys = trades[trades['buyer'] == bot]
    sells = trades[trades['seller'] == bot]
    bot_stats.append({'bot': bot, 'total_trades': len(buys) + len(sells), 'buy_volume': buys['quantity'].sum(), 'sell_volume': sells['quantity'].sum(), 'net_volume': buys['quantity'].sum() - sells['quantity'].sum(), 'unique_symbols': len(set(buys['symbol'].unique()) | set(sells['symbol'].unique()))})
bot_df = pd.DataFrame(bot_stats).sort_values('total_trades', ascending=False)
print(bot_df)
fig, ax = plt.subplots(2, 2, figsize=(16, 10))
bot_df.set_index('bot')['total_trades'].plot(kind='bar', ax=ax[0, 0], title='Total Trades per Bot')
bot_df.set_index('bot')[['buy_volume', 'sell_volume']].plot(kind='bar', ax=ax[0, 1], title='Buy vs Sell Volume')
bot_df.set_index('bot')['net_volume'].plot(kind='bar', ax=ax[1, 0], title='Net Volume (positive = net buyer)')
bot_df.set_index('bot')['unique_symbols'].plot(kind='bar', ax=ax[1, 1], title='Unique Symbols Traded')
plt.tight_layout()
plt.savefig('eda_bot_activity.png', dpi=200)
print('Saved: eda_bot_activity.png\n')
print('=== 2. MOST FREQUENT BOT PAIRS & SYMBOLS (this reveals the algos) ===')
pair_symbol = trades.groupby(['buyer', 'seller', 'symbol']).agg(trade_count=('timestamp', 'count'), total_qty=('quantity', 'sum'), avg_price=('price', 'mean')).reset_index().sort_values('trade_count', ascending=False)
print(pair_symbol.head(30))
pair_matrix = trades.groupby(['buyer', 'seller']).size().unstack(fill_value=0)
plt.figure(figsize=(12, 8))
sns.heatmap(pair_matrix, annot=True, fmt='d', cmap='Blues', linewidths=0.5)
plt.title('Total Trades Between Bot Pairs')
plt.tight_layout()
plt.savefig('eda_pair_heatmap.png', dpi=200)
print('Saved: eda_pair_heatmap.png\n')
print('=== 3. QUANTITY DISTRIBUTION ===')
print('Overall top quantities:\n', trades['quantity'].value_counts().head(20))
for sym in trades['symbol'].value_counts().head(6).index:
    print(f'\n{sym} quantities:\n', trades[trades['symbol'] == sym]['quantity'].value_counts().head(12))
top_syms = trades['symbol'].value_counts().head(6).index
fig, axes = plt.subplots(2, 3, figsize=(18, 10))
axes = axes.flatten()
for i, sym in enumerate(top_syms):
    sns.histplot(trades[trades['symbol'] == sym]['quantity'], discrete=True, ax=axes[i])
    axes[i].set_title(sym)
plt.tight_layout()
plt.savefig('eda_quantity_patterns.png', dpi=200)
print('Saved: eda_quantity_patterns.png\n')
print('=== 4. TOP TIME BURSTS (10-second windows) ===')
trades['time_bin_10s'] = trades['timestamp'] // 10000 * 10000
bursts = trades.groupby(['time_bin_10s', 'buyer', 'seller', 'symbol']).size().reset_index(name='trades_in_bin')
print(bursts.nlargest(20, 'trades_in_bin'))
trades.groupby('day').size().plot(kind='bar', title='Trades per Day')
plt.savefig('eda_daily_volume.png', dpi=200)
print('Saved: eda_daily_volume.png\n')
print('=== 5. NET POSITION BY BOT & SYMBOL ===')
net_pos = pd.DataFrame(index=trades['symbol'].unique(), columns=bots, dtype=float).fillna(0)
for sym in net_pos.index:
    for bot in bots:
        buy_vol = trades[(trades['symbol'] == sym) & (trades['buyer'] == bot)]['quantity'].sum()
        sell_vol = trades[(trades['symbol'] == sym) & (trades['seller'] == bot)]['quantity'].sum()
        net_pos.loc[sym, bot] = buy_vol - sell_vol
print(net_pos.astype(int))
plt.figure(figsize=(12, 8))
sns.heatmap(net_pos.astype(int), annot=True, fmt='d', cmap='RdYlGn', center=0, linewidths=0.5)
plt.title('Net Position Heatmap (positive = net buyer)')
plt.tight_layout()
plt.savefig('eda_net_position_heatmap.png', dpi=200)
print('Saved: eda_net_position_heatmap.png\n')
bot_df.to_csv('bot_stats.csv', index=False)
pair_symbol.to_csv('frequent_pair_symbol.csv', index=False)
net_pos.to_csv('net_positions.csv')
bursts.nlargest(50, 'trades_in_bin').to_csv('top_bursts.csv', index=False)
print('=== EDA PIPELINE FINISHED ===')
print('Key files created:')
print('bot_stats.csv')
print(' frequent_pair_symbol.csv')
print(' net_positions.csv')
print(' top_bursts.csv')
print(' 5 PNG plots (open them!)')
print('\nNext step: Paste the printed tables (especially bot_df, top 20 of pair_symbol, and net_pos) here.')
print('I will immediately tell you which bots have deterministic algorithms and how to exploit them.')