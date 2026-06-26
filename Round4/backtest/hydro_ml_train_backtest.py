import numpy as np
import pandas as pd
import json
import glob
PRODUCT = 'HYDROGEL_PACK'
SEQ_LEN = 20
HIDDEN = 16
LR = 0.001
EPOCHS = 3
THRESH = 6

def load_data(path):
    dfs = []
    for d in [1, 2, 3]:
        f = glob.glob(f'{path}/prices_round_4_day_{d}*.csv')[0]
        df = pd.read_csv(f, sep=';')
        df = df[df['product'] == PRODUCT].copy()
        df['day'] = d
        dfs.append(df)
    df = pd.concat(dfs)
    df['mid'] = df['mid_price']
    df['ret'] = df['mid'].diff().fillna(0)
    return df

def create_target(df):
    future = df['mid'].shift(-20) - df['mid']
    y = np.zeros(len(df))
    y[future > THRESH] = 1
    y[future < -THRESH] = -1
    return y

def build_sequences(X, y):
    Xs, ys = ([], [])
    for i in range(SEQ_LEN, len(X)):
        Xs.append(X[i - SEQ_LEN:i])
        ys.append(y[i])
    return (np.array(Xs), np.array(ys))

class RNN:

    def __init__(self, input_dim, hidden_dim):
        self.Wx = np.random.randn(input_dim, hidden_dim) * 0.1
        self.Wh = np.random.randn(hidden_dim, hidden_dim) * 0.1
        self.bh = np.zeros(hidden_dim)
        self.Wo = np.random.randn(hidden_dim) * 0.1
        self.bo = 0.0

    def forward(self, X):
        h = np.zeros(HIDDEN)
        for t in range(len(X)):
            h = np.tanh(X[t] @ self.Wx + h @ self.Wh + self.bh)
        out = np.tanh(h @ self.Wo + self.bo)
        return (out, h)

    def train(self, X, y):
        for ep in range(EPOCHS):
            for i in range(len(X)):
                xi = X[i]
                yi = y[i]
                out, h = self.forward(xi)
                loss_grad = out - yi
                self.Wo -= LR * loss_grad * h
                self.bo -= LR * loss_grad
                dh = loss_grad * self.Wo * (1 - h ** 2)
                for t in range(len(xi)):
                    self.Wx -= LR * np.outer(xi[t], dh)
                    self.Wh -= LR * np.outer(h, dh)
                    self.bh -= LR * dh

def backtest(df, preds):
    cash, pos = (0, 0)
    equity = []
    trades = 0
    for i in range(len(preds)):
        row = df.iloc[i + SEQ_LEN]
        bb = row['bid_price_1']
        ba = row['ask_price_1']
        mid = row['mid']
        p = preds[i]
        if abs(p) < 0.6:
            equity.append(cash + pos * mid)
            continue
        if pos == 0:
            if p > 0.6:
                cash -= (bb + 1) * 40
                pos += 40
                trades += 1
            elif p < -0.6:
                cash += (ba - 1) * 40
                pos -= 40
                trades += 1
        elif pos > 0 and p < 0:
            cash += bb * pos
            pos = 0
            trades += 1
        elif pos < 0 and p > 0:
            cash -= ba * -pos
            pos = 0
            trades += 1
        equity.append(cash + pos * mid)
    pnl = equity[-1]
    return (pnl, trades)

def main(data_dir):
    df = load_data(data_dir)
    y = create_target(df)
    X = df[['ret']].values
    X = (X - X.mean()) / (X.std() + 1e-09)
    Xs, ys = build_sequences(X, y)
    split = int(len(Xs) * 0.8)
    Xtr, Xte = (Xs[:split], Xs[split:])
    ytr, yte = (ys[:split], ys[split:])
    model = RNN(input_dim=1, hidden_dim=HIDDEN)
    model.train(Xtr, ytr)
    preds = []
    for i in range(len(Xte)):
        p, _ = model.forward(Xte[i])
        preds.append(p)
    pnl, trades = backtest(df.iloc[split:], preds)
    print({'pnl': pnl, 'trades': trades})
    model_data = {'Wx': model.Wx.tolist(), 'Wh': model.Wh.tolist(), 'bh': model.bh.tolist(), 'Wo': model.Wo.tolist(), 'bo': model.bo}
    with open('rnn_model.json', 'w') as f:
        json.dump(model_data, f)
if __name__ == '__main__':
    main('E:/Codes/Prosperity 4/Round4/backtest')