# Round 5 — Grand Finale: Multi-Product Universe

Round 5 is the final round of the competition, opening up the entire multi-product universe (comprising over 50 products across various categories like Pebbles, Sleep Pods, Translators, Microchips, and Visors). 

---

## 📈 Products Overview

The tradable universe is expanded to include diverse categories, each exhibiting specific microstructural properties:
- **Pebbles (L, M, S, XS, XL):** High-volume spread instruments.
- **Sleep Pods (Polyester, Suede, Cotton, Lamb Wool, Nylon):** Correlated retail commodities.
- **Microchips (Square, Circle, Oval, Rectangle, Triangle):** High-frequency electronics components.
- **Translators (Void Blue, Astro Black, Space Gray, Eclipse Charcoal, Graphite Mist):** Structured communication products.
- **Snackpacks (Raspberry, Vanilla, Strawberry, Pistachio, Chocolate):** Fast-moving consumer goods.

---

## 🛠️ Strategy Implementation

We designed a scalable, unified multi-product algorithm to handle market making and aggressive taking across all active books:

### 1. Order Book Imbalance (OBI) Taking:
- Calculate the rolling Order Book Imbalance (OBI) using aggregated bids and asks:
  $$\text{OBI} = \frac{\text{bid\_volume} - \text{ask\_volume}}{\text{bid\_volume} + \text{ask\_volume}}$$
- **Aggressive Take:**
  - If $\text{OBI} > \text{Threshold}$ (0.75 to 0.80), execute aggressive buy orders against the best ask.
  - If $\text{OBI} < -\text{Threshold}$, execute aggressive sell orders against the best bid.

### 2. Microprice & Inventory Skew MM:
- **Microprice Projection:** Compute the microprice to capture temporary momentum shifts:
  $$\text{Microprice} = \text{mid\_price} + \left(\text{OBI} \times \text{spread} \times 0.5\right)$$
- **Inventory Skew:** Lean passive quotes in the opposite direction of our current position to encourage inventory mean reversion:
  $$\text{Skew} = \frac{\text{current\_position}}{\text{Position\_Limit}} \times \text{Skew\_Aggressiveness}$$
- **Quoting Execution:** Place passive buy and sell orders at optimized margins:
  - $\text{Our\_Bid} = \text{round}\left(\text{Microprice} - \text{edge} - \text{Skew}\right)$
  - $\text{Our\_Ask} = \text{round}\left(\text{Microprice} + \text{edge} - \text{Skew}\right)$

---

## 📊 Performance Results
- **Performance:** Our OBI-based microprice market maker generated over **22,000 XIRECs** on backtests (`2.py` strategy), demonstrating robustness in multi-product, high-volume regimes.
