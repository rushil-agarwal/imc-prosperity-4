import pandas as pd
import glob
from pathlib import Path
print('=== LOADING ALL PRICE AND TRADE FILES ===\n')
price_files = sorted(glob.glob('prices_round_4_day_*.csv'))
trade_files = sorted(glob.glob('trades_round_4_day_*.csv'))
print(f'Found {len(price_files)} price files: {price_files}')
print(f'Found {len(trade_files)} trade files: {trade_files}\n')
price_dfs = []
for f in price_files:
    df = pd.read_csv(f, sep=';')
    price_dfs.append(df)
prices = pd.concat(price_dfs, ignore_index=True)
print('=== PRICE FILES SUMMARY ===')
print(f'Total price rows: {len(prices):,}')
print('Products:', sorted(prices['product'].unique()))
for product in ['HYDROGEL_PACK', 'VELVETFRUIT_EXTRACT']:
    dfp = prices[prices['product'] == product]
    if not dfp.empty:
        print(f'\n--- {product} ---')
        print(dfp['mid_price'].describe())
        print(f"Mean mid: {dfp['mid_price'].mean():.2f}")
        print(f"Std mid:  {dfp['mid_price'].std():.2f}")
        print(f"Min mid:  {dfp['mid_price'].min():.2f} | Max mid: {dfp['mid_price'].max():.2f}")
prices['spread'] = prices['ask_price_1'] - prices['bid_price_1']
print('\nSpread stats by product:')
print(prices.groupby('product')['spread'].describe())
trade_dfs = []
for f in trade_files:
    df = pd.read_csv(f, sep=';')
    trade_dfs.append(df)
trades = pd.concat(trade_dfs, ignore_index=True)
print('\n=== TRADE FILES SUMMARY ===')
print(f'Total trades: {len(trades):,}')
print('Products traded:', sorted(trades['symbol'].unique()))
for product in ['HYDROGEL_PACK', 'VELVETFRUIT_EXTRACT']:
    dft = trades[trades['symbol'] == product]
    if not dft.empty:
        print(f'\n--- Trades for {product} ---')
        print(f"Total volume: {dft['quantity'].sum():,}")
        print(f"Average price: {dft['price'].mean():.2f}")
        print('\nTop buyers (Mark bots):')
        print(dft['buyer'].value_counts().head(10))
        print('\nTop sellers (Mark bots):')
        print(dft['seller'].value_counts().head(10))
vev_products = [p for p in trades['symbol'].unique() if p.startswith('VEV_')]
if vev_products:
    print('\n=== VEV VOUCHERS SUMMARY ===')
    vev_trades = trades[trades['symbol'].isin(vev_products)]
    print(vev_trades.groupby('symbol').agg({'quantity': 'sum', 'price': 'mean'}))
print('\n=== ANALYSIS COMPLETE ===')
print('Send me the full output of this script.')