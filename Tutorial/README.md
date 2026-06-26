# Tutorial Round — Emeralds & Tomatoes

The Tutorial Round introduces the foundational structure of the IMC Prosperity platform, including standard datamodels, order formats, backtesting workflows, and basic trading constructs.

---

## 📈 Products Overview

### 1. EMERALDS (Position Limit: 80)
- **Behavior:** Perfectly stable price. The true fair value is anchored at **10,000** and never drifts.
- **Liquidity:** External bots quote a wide spread (9,992 bid / 10,008 ask). 

### 2. TOMATOES (Position Limit: 80)
- **Behavior:** Drifting mid-price with high tick-level negative autocorrelation (lag-1 autocorr $\approx -0.42$). The asset exhibits strong tick-level mean-reverting behavior around a slow structural drift.

---

## 🛠️ Strategy Implementation

### Emeralds Logic:
1. **Aggressive Taking:** Buy immediately if ask $< 10,000$; sell immediately if bid $> 10,000$.
2. **Passive Quoting:** Provide two-sided liquidity around the fair value:
   - Our Bid = $\min(\text{best\_bid} + 1, 9,999)$
   - Our Ask = $\max(\text{best\_ask} - 1, 10,001)$
3. **Inventory Management:** Apply a soft inventory unwind offset when the position size exceeds 40 units to shift quotes and flatten inventory, ensuring we remain active on both sides.

### Tomatoes Logic:
1. **Fair Value Tracking:** Maintain a slow Exponential Moving Average (EMA) with an $\alpha = 0.03$ to model the fair value anchor.
2. **Z-Score Quote Lean:** Maintain a rolling window of mid-prices (25 ticks). Lean quotes based on the current z-score relative to the EMA:
   - Shift bid/ask quotes downward when price is overvalued (high z-score).
   - Shift bid/ask quotes upward when price is undervalued (low z-score).
3. **Inventory Skew:** Adjust quote spreads to skew bid/ask size relative to our net position.

---

## 📊 Performance Results
- **Official Backtester PnL:** **24,494 XIRECs** over 2 days.
- **Platform Performance:** Consistently finished near the ~28th percentile of initial runs.
