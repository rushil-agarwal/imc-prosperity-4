# Round 4 — Counterparty Analysis & Exotic Derivatives

Round 4 introduces market transparency by disclosing the unique counterparty IDs (neuro-robotics "Mark X" bots) for all trades, enabling counterparty reverse-engineering.

---

## 📈 Products & Mechanics Overview

### 1. Algorithmic Challenge (HYDROGEL_PACK, VELVETFRUIT_EXTRACT, and VEV Options)
- Same product set as Round 3, but the `Trade` class now includes the `buyer` and `seller` fields containing the names of the trading bots (e.g., `Mark 14`, `Mark 01`, `Mark 22`).

### 2. Manual Challenge (Exotic Options on AETHER_CRYSTAL)
- **Chooser Options:** Expires in 3 weeks. Converts to standard call or put option after 2 weeks, selecting the side that is in the money.
- **Binary Put Options:** Pays a fixed amount (10 XIRECs) if the underlying is below the strike at expiry; otherwise, pays 0.
- **Knock-Out Put Options:** Behaves like a standard put unless the underlying price ever drops below the barrier (35 XIRECs), in which case it immediately expires worthless.

---

## 🛠️ Strategy Implementation

### Counterparty ID Exploitation:
We performed exploratory data analysis on trade logs to identify specific patterns in bot behavior:
1. **Mark 01 ↔ Mark 22 (Options Liquidity):**
   - **Discovery:** `Mark 01` acts as a relentless fixed-discount options buyer, and `Mark 22` is the matching seller.
   - **Exploit Rule:** Coded a sniping module to sell option contracts directly to `Mark 01` at his exact acceptance prices:
     - `VEV_6000` / `VEV_6500`: Sell at exactly **0.0** (guaranteed fills).
     - `VEV_5500` / `VEV_5400`: Sell at exactly **mid - 0.5**.
     - `VEV_5300`: Sell at exactly **mid - 1.0**.
2. **Mark 14 ↔ Mark 38 (HYDROGEL Market Making):**
   - **Discovery:** These bots transact with each other at a fixed discount: `HYDROGEL_PACK` at **mid - 8.0** and `VEV_4000` at **mid - 10.5**.
   - **Exploit Rule:** Quote bids at **mid - 7.9** and asks at **mid - 9.9** to front-run their pricing and capture high-edge spreads.
3. **Mark 55 ↔ Mark 14 (VELVETFRUIT Flow):**
   - **Discovery:** Transacted at **mid + 2.5**.
   - **Exploit Rule:** Fade inventory against `Mark 67` (pure buyer) and `Mark 49` (pure seller).

---

## 📊 Performance Results
- **Sniping Strategy:** Directly selling to `Mark 01`'s predictable demand profile provided a zero-inventory option strategy, yielding highly robust and stable algorithmic PnL.
