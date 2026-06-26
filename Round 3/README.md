# Round 3 — Option Pricing & Delta Hedging

Round 3 introduces option contracts and underlying volatility modeling, requiring the construction of a Black-Scholes pricing and delta-hedging framework.

---

## 📈 Products Overview

### 1. HYDROGEL_PACK (HP) (Position Limit: 200)
- **Behavior:** Low-volatility, stable product with strong mean-reverting tendencies around 10,000.

### 2. VELVETFRUIT_EXTRACT (VE) (Position Limit: 200)
- **Behavior:** Underlying asset for options contracts. Exhibits moderate volatility and a slow structural drift (~5240 to 5260 range).

### 3. VELVETFRUIT_EXTRACT_VOUCHERS (VEV) (Position Limit: 300)
- **Behavior:** 10 European call option contracts on `VELVETFRUIT_EXTRACT` with strikes from 4000 to 6500. Time to expiry is 7 days, and they exhibit a prominent implied volatility (IV) smile structure around ATM (ATM IV $\approx 0.18$ to $0.20$).

---

## 🛠️ Strategy Implementation

### Options Pricing Framework (Black-Scholes):
1. **BS Call Pricing (`_bs_call`):** Priced vouchers using the Black-Scholes formula for European call options:
   $$d_1 = \frac{\ln(S/K) + (r + \sigma^2/2)T}{\sigma\sqrt{T}}, \quad d_2 = d_1 - \sigma\sqrt{T}$$
   $$C = S N(d_1) - K e^{-rT} N(d_2)$$
2. **BS Delta Calculation (`_bs_delta`):** Computed option delta to determine price sensitivity to underlying movements:
   $$\Delta = N(d_1)$$
3. **Implied Volatility Smile:** ATM strikes (5300, 5400) and deep-in-the-money strikes (4000) were priced with calibrated IV values to capture mispriced volatility.

### Dynamic Delta Hedging:
1. **Net Portfolio Delta:** Summed the delta contribution of all option contracts:
   $$\text{Net\_Delta} = \sum (\text{position} \times \Delta)$$
2. **Hedge Execution:** Hedged option exposure by trading the underlying asset `VELVETFRUIT_EXTRACT` in the opposite direction of the net delta to construct a delta-neutral portfolio.

---

## 📊 Performance Results
- **Algorithm Performance:** Reached **+1,700 XIRECs** on backtests using Black-Scholes option market making combined with delta-hedging.
- **Key Learnings:** Relying on static IV parameters and continuously delta-hedging removed potential directional profits. Highlighted the necessity of using time-based schedules and exploiting counterparty behavior in future rounds.
