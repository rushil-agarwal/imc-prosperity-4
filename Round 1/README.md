# Round 1 — Ash-Coated Osmium & Intarian Pepper Root

Round 1 introduces directionally trending products and requires a shift from pure market making to trend-following logic and regime projection.

---

## 📈 Products Overview

### 1. ASH_COATED_OSMIUM (Position Limit: 80)
- **Behavior:** Structurally identical to Emeralds from the Tutorial Round. Fair value is perfectly stable at **10,000**.
- **Liquidity:** External market makers quote a spread around 9,994 / 10,010. Bids cross 10,000 on roughly 8.6% of ticks, providing profitable aggressive selling opportunities.

### 2. INTARIAN_PEPPER_ROOT (Position Limit: 80)
- **Behavior:** On Day 0, Pepper exhibit a near-perfect linear uptrend ($R^2 > 0.9999$), rising +1,000 points per day ($12,000 \to 13,000$). However, on subsequent days (Day 1 & Day 2), the trend regime shifts to flat/stationary or has different slopes.

---

## 🛠️ Strategy Implementation

### Ash-Coated Osmium Logic:
- Reused the Emeralds stable fair-value market-making strategy.
- Implemented aggressive take orders on mispriced ticks ($\le 9,999$ ask to buy, $\ge 10,001$ bid to sell).
- Implemented passive market-making orders at standard margins, utilizing a soft inventory unwind (above 40 position) to keep inventory flat.

### Intarian Pepper Root Logic:
1. **Slope Estimation:** Track the session opening mid-price and estimate the rolling slope:
   $$\text{Slope} = \frac{\text{mid\_price} - \text{open\_price}}{\text{ticks\_elapsed}}$$
2. **EOD Forecast:** Forecast the end-of-day mid-price:
   $$\text{Forecast\_End} = \text{mid\_price} + \max(0, \text{Slope}) \times \text{remaining\_ticks}$$
3. **Inventory Targeting:** Convert the projected edge into a target inventory position:
   $$\text{Target} = \text{clamp}\left(\frac{\text{Forecast\_End} - \text{mid\_price}}{\text{Divisor}}, 0, 80\right)$$
   - Divisor was optimized to **20** to hold long positions longer during strong trends.
4. **Breakdown Gate:** Dump 20-30 units of position immediately if the mid-price breaks down more than 18 points from its session peak AND crosses below a fast EMA ($\alpha=0.05$).

---

## 📊 Performance Results
- **Day 0 Backtest:** **58,856 XIRECs** (49,433 on Pepper, 9,423 on Osmium).
- **Platform Performance:** Stable cap of **9,871 XIRECs** per day due to Pepper's regime change (flat) on Days 1 and 2, which capped further trend-following profits.
