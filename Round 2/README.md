# Round 2 — Market Access Fee & Volume Imbalance Quoting

Round 2 retains the same product universe (`ASH_COATED_OSMIUM` and `INTARIAN_PEPPER_ROOT`) but introduces an operational fee mechanism (Market Access Fee) and expands the volume profile of order books.

---

## 📈 Products & Mechanics Overview

### 1. Market Access Fee (MAF)
- **Behavior:** Participants can bid for advanced queue priority. Bidding too low decreases fill rates, while bidding too high increases costs.
- **Optimization:** A bid of **500 XIRECs** was calculated to secure top-tier execution priority, yielding a 25% increase in fill rate on both products. The incremental PnL generated from higher passive fills easily justified the fee.

### 2. ASH_COATED_OSMIUM (Position Limit: 80)
- Structurally stable (fair value 10,000). The focus shifted to optimizing passive fills using volume-based signals.

### 3. INTARIAN_PEPPER_ROOT (Position Limit: 80)
- Trend regime behaved favorably during this round, allowing the slope-forecast logic to extract high directional profits.

---

## 🛠️ Strategy Implementation

### Volume Imbalance Quoting (Osmium):
1. **Order Book Imbalance (OBI):** Calculate OBI using the volumes at the best bid and ask:
   $$\text{Imbalance} = \frac{\text{bid\_volume} - \text{ask\_volume}}{\text{bid\_volume} + \text{ask\_volume}}$$
2. **Quote Leaning:** Adjust the passive bid and ask price based on OBI:
   - When $\text{Imbalance} > 0.2$ (strong buying interest), lean the bid price upward: $\min(\text{best\_bid} + 1 + \text{skew}, \text{FAIR} - 1)$.
   - When $\text{Imbalance} < -0.2$ (strong selling interest), lean the ask price downward: $\max(\text{best\_ask} - 1 + \text{skew}, \text{FAIR} + 1)$.
3. **Passive Quoting Size:** Sized passive quoting levels dynamically based on current inventory bounds to capture maximum spread.

---

## 📊 Performance Results
- **Cumulative Algorithmic PnL:** Jumped to **85,000 XIRECs** (up from 15,000 in Round 1).
- **Manual Challenge PnL:** **200,000 XIRECs** achieved through optimal budget allocation across research, scale, and speed parameters.
- **Round Total:** **285,000 XIRECs** (including manual challenge).
