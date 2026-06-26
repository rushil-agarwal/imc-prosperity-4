import pandas as pd
from pathlib import Path

def analyze_pair(buyer, seller, symbol, day=1):
    trades = pd.read_csv(f'./ROUND_4/trades_round_4_day_{day}.csv', sep=';')
    pair_trades = trades[(trades['buyer'] == buyer) & (trades['seller'] == seller) & (trades['symbol'] == symbol)].copy()
    prices = pd.read_csv(f'./ROUND_4/prices_round_4_day_{day}.csv', sep=';')
    prices = prices[prices['product'] == symbol][['timestamp', 'bid_price_1', 'ask_price_1', 'mid_price']]
    merged = pd.merge_asof(pair_trades.sort_values('timestamp'), prices.sort_values('timestamp'), on='timestamp', direction='backward')
    merged['slippage'] = merged['price'] - merged['mid_price']
    print(f'\n=== {buyer} - {seller} on {symbol} ===')
    print(merged[['timestamp', 'price', 'mid_price', 'slippage', 'quantity']].describe())
    print('\nTrade price vs mid distribution:')
    print(merged['slippage'].value_counts().head(10))
    return merged
analyze_pair('Mark 01', 'Mark 22', 'VEV_5500')
analyze_pair('Mark 01', 'Mark 22', 'VEV_5400')
analyze_pair('Mark 01', 'Mark 22', 'VEV_5300')
analyze_pair('Mark 14', 'Mark 38', 'VEV_4000')
analyze_pair('Mark 55', 'Mark 14', 'VELVETFRUIT_EXTRACT')