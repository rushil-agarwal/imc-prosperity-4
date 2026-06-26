import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
prices1 = pd.read_csv('./ROUND_4/prices_round_4_day_1.csv')
prices2 = pd.read_csv('./ROUND_4/prices_round_4_day_2.csv')
prices3 = pd.read_csv('./ROUND_4/prices_round_4_day_3.csv')
trades1 = pd.read_csv('./ROUND_4/trades_round_4_day_1.csv')
trades2 = pd.read_csv('./ROUND_4/trades_round_4_day_2.csv')
trades3 = pd.read_csv('./ROUND_4/trades_round_4_day_3.csv')
prices = pd.concat([prices1, prices2, prices3], ignore_index=True)
trades = pd.concat([trades1, trades2, trades3], ignore_index=True)
prices = prices.sort_values(['product', 'timestamp'])
trades = trades.sort_values(['symbol', 'timestamp'])
prices['mid'] = (prices['bid_price_1'] + prices['ask_price_1']) / 2
buyers = trades[['timestamp', 'symbol', 'price', 'quantity', 'buyer']].copy()
buyers['trader'] = buyers['buyer']
buyers['side'] = 1
sellers = trades[['timestamp', 'symbol', 'price', 'quantity', 'seller']].copy()
sellers['trader'] = sellers['seller']
sellers['side'] = -1
df = pd.concat([buyers, sellers], ignore_index=True)
df = df.dropna(subset=['trader'])
df = df.sort_values(['trader', 'timestamp'])
df = df.merge(prices[['timestamp', 'product', 'mid']], left_on=['timestamp', 'symbol'], right_on=['timestamp', 'product'], how='left')
df['dt'] = df.groupby('trader')['timestamp'].diff()
df['mid_change'] = df.groupby('symbol')['mid'].diff()
df['future_mid'] = df.groupby('symbol')['mid'].shift(-5)
df['impact'] = (df['future_mid'] - df['mid']) * df['side']
df['signed_qty'] = df['side'] * df['quantity']
behavior = df.groupby('trader').agg({'side': ['mean', 'std'], 'quantity': ['mean', 'std', 'sum'], 'price': ['std']})
behavior.columns = ['_'.join(col) for col in behavior.columns]
timing = df.groupby('trader')['dt'].agg(['mean', 'std'])
timing.columns = ['dt_mean', 'dt_std']
reaction = df.groupby('trader').apply(lambda x: np.corrcoef(x['side'], x['mid_change'])[0, 1] if len(x) > 2 else 0).to_frame(name='reaction')
impact = df.groupby('trader')['impact'].mean().to_frame(name='impact')
inventory = df.groupby('trader')['signed_qty'].cumsum()
inventory_stats = inventory.groupby(df['trader']).agg(['max', 'min', 'std'])
inventory_stats.columns = ['inv_max', 'inv_min', 'inv_std']
features = pd.concat([behavior, timing, reaction, impact, inventory_stats], axis=1)
features = features.fillna(0)
scaler = StandardScaler()
X = scaler.fit_transform(features)
kmeans = KMeans(n_clusters=5, random_state=0, n_init=10)
features['cluster'] = kmeans.fit_predict(X)
for c in sorted(features['cluster'].unique()):
    print('\n====================')
    print(f'CLUSTER {c}')
    print('====================')
    print(features[features['cluster'] == c].describe())
print('\nTop Positive Impact Traders:')
print(features.sort_values('impact', ascending=False).head(10))
print('\nTop Negative Impact Traders:')
print(features.sort_values('impact').head(10))
print('\nMost Deterministic Traders (low dt_std):')
print(features.sort_values('dt_std').head(10))

def plot_trader(trader_id):
    d = df[df['trader'] == trader_id].copy()
    if len(d) == 0:
        print('No data')
        return
    plt.figure(figsize=(12, 5))
    plt.plot(d['timestamp'], d['mid'], label='mid', alpha=0.7)
    plt.scatter(d['timestamp'], d['price'], c=d['side'], cmap='bwr', s=20)
    plt.title(f'Trader: {trader_id}')
    plt.xlabel('Timestamp')
    plt.ylabel('Price')
    plt.legend()
    plt.show()
top_traders = features.sort_values('impact', ascending=False).head(5).index.tolist()
for t in top_traders:
    plot_trader(t)
features.to_csv('trader_features.csv')
df.to_csv('processed_trades.csv')
print('\nEDA COMPLETE')