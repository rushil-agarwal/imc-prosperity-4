# IMC Prosperity 4 — Algorithmic Trading Strategies

This repository contains my algorithmic trading strategies, backtesting workflows, and exploratory data analysis (EDA) for the **IMC Prosperity 4 Challenge**, a premier 15-day global algorithmic trading competition held in April 2026.

## 🏆 Performance Overview
- **Final Global Rank:** 960th out of 20,000+ active participants.
- **Top 5%** finish globally.
- Total final cumulative PnL exceeded **385,000 XIRECs** by Round 2 and continued to build through Round 5.

---

## 📂 Repository Structure

The repository is organized by round folders, representing the sequential introduction of new commodities and derivatives throughout the competition:

```
├── Tutorial/           # Intro: EMERALDS, TOMATOES (Market making & basic mean reversion)
├── Round 1/            # ASH_COATED_OSMIUM, INTARIAN_PEPPER_ROOT (Anchor prices & linear trends)
├── Round 2/            # MAF Optimization & Imbalance-skewed Market Making
├── Round 3/            # Option Pricing (Black-Scholes call pricing & Delta Hedging on VEV)
├── Round 4/            # Counterparty ID Exploitation ("Mark X" bots) & Aether Crystal Exotics
├── Round5/             # Grand Finale: Multi-product Universe (OBI & microprice MM)
└── README.md           # Repository-level documentation (this file)
```

---

## 📊 Summary of Rounds and Strategies

### 🔹 [Tutorial Round](./Tutorial/README.md)
- **Products:** `EMERALDS` (stable) & `TOMATOES` (drifts with tick-level autocorrelation).
- **Core Logic:**
  - `EMERALDS`: Fixed fair value anchor at 10,000; passive MM quoting using inventory-skewed quoting offsets and a soft inventory unwind block.
  - `TOMATOES`: Z-score estimation around a slow EMA (alpha=0.03) to lean quoting offsets.

### 🔹 [Round 1](./Round%201/README.md)
- **Products:** `ASH_COATED_OSMIUM` (stable) & `INTARIAN_PEPPER_ROOT` (linear uptrend).
- **Core Logic:**
  - `ASH_COATED_OSMIUM`: Reused the emeralds fair-value market-making strategy.
  - `INTARIAN_PEPPER_ROOT`: Directional trend-following using early-session slope projection. Calculated projected end-of-day edge to size target inventory. Implemented breakdown protection to dump inventory if price drops below EMA.

### 🔹 [Round 2](./Round%202/README.md)
- **Products:** Round 1 products + Market Access Fee (MAF) bidding mechanism.
- **Core Logic:**
  - Implemented imbalance-skewed passive quoting on `ASH_COATED_OSMIUM` by shifting quotes based on bid-ask volume ratio.
  - Optimized the MAF bid function (bidding 500) to secure top-tier execution, resulting in 25% higher fill volume and an algorithmic PnL increase from 15,000 to **85,000 XIRECs**.

### 🔹 [Round 3](./Round%203/README.md)
- **Products:** `HYDROGEL_PACK` (stable), `VELVETFRUIT_EXTRACT` (drifts), and `VELVETFRUIT_EXTRACT_VOUCHER` (European call option contracts on Velvetfruit).
- **Core Logic:**
  - Implemented a complete Black-Scholes options pricing framework (`_bs_call` and `_bs_delta`).
  - Managed net portfolio delta by dynamically hedging option positions using the underlying `VELVETFRUIT_EXTRACT`.

### 🔹 [Round 4](./Round4/README.md)
- **Products:** Round 3 products with newly disclosed counterparty IDs (neuro-robotics "Mark X" bots).
- **Core Logic:**
  - Performed slippage analysis to reverse-engineer bot behavior. Identifed "Mark 01" as a relentless options buyer accepting fixed slippage discounts.
  - Coded a highly profitable options sniping strategy to sell directly into Mark 01's bids, outperforming standard market makers.
  - Manual Challenge: Priced exotic derivatives on `AETHER_CRYSTAL` (Chooser options, Binary Puts, and Knock-Out Puts).

### 🔹 [Round 5](./Round5/README.md)
- **Products:** Entire universe of products (Pebbles, Oxygen Shakes, Microchips, Sleep Pods, translators, etc.).
- **Core Logic:**
  - Developed a scalable multi-product trading algorithm utilizing Order Book Imbalance (OBI) thresholds to take aggressive liquidity.
  - Combined OBI momentum signals with inventory-aware microprice adjustments to place passive bids and asks.

---

## 🛠️ Verification & Building
All strategies conform to the official platform interface:
- Standard class `Trader` in a single file `trader.py`.
- Interface: `run(self, state: TradingState) -> tuple[dict[Symbol, list[Order]], int, str]`.
- All local codes have been formatted and stripped of comments to make them production-ready.
