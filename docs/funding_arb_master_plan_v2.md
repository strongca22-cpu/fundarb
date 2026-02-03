# Funding Rate Arbitrage: Master Plan v2

## Strategic Vision

Build a multi-asset, delta-neutral funding arbitrage portfolio that generates consistent yield while maintaining upside exposure to crypto appreciation. Scale from BTC-only to a diversified portfolio across major assets.

**Core Structure (Per Asset):**
- 70% Hedged (spot + short perp) → Funding yield
- 30% Unhedged (spot only) → Price appreciation

**Target Steady-State Portfolio:** $100k+ across 3-5 assets

---

## Current Starting Position

| Location | Asset | Amount | Status |
|----------|-------|--------|--------|
| Coinbase | BTC | ~$25,000 | Existing |
| Hyperliquid | — | $0 | To fund |
| Cash for deployment | USDC | $2-3k initial, $10k over 2 weeks | Available |

**Monthly Contribution Capacity:** $200

---

## Portfolio Structure Template

### Per-Asset Allocation (70/30 Model)

For each asset added to the portfolio:

```
┌─────────────────────────────────────────┐
│           ASSET ALLOCATION              │
├─────────────────────────────────────────┤
│  70% HEDGED                             │
│  ├── 35% Spot (Coinbase)                │
│  └── 35% Short Perp (Hyperliquid)       │
│       → Generates funding yield         │
│       → Delta neutral                   │
├─────────────────────────────────────────┤
│  30% UNHEDGED                           │
│  └── 30% Spot only (Coinbase)           │
│       → Price appreciation exposure     │
│       → Participates in bull runs       │
└─────────────────────────────────────────┘
```

### Target Portfolio Evolution

| Phase | Timeline | Assets | Total Capital | Structure |
|-------|----------|--------|---------------|-----------|
| 1 | Month 1-2 | BTC | $35-45k | 70/30 BTC |
| 2 | Month 3-6 | BTC, ETH | $50-70k | 60% BTC, 40% ETH |
| 3 | Month 6-12 | BTC, ETH, SOL | $75-100k | 50% BTC, 35% ETH, 15% SOL |
| 4 | Year 2+ | BTC, ETH, SOL, +1 | $100k+ | Diversified |

---

## Asset Expansion Roadmap

### Tier 1: BTC (Foundation)

**Status:** First to implement

| Attribute | Value |
|-----------|-------|
| Target allocation | 50-60% of portfolio |
| Funding profile | Stable, lower yield |
| Avg funding (normal) | 0.010-0.015%/8hr |
| Volatility | Lowest |
| Liquidity | Deepest |
| Role | Foundation, stability |

**Why first:** Most liquid, most stable, lowest execution risk. Proves the system works before adding complexity.

### Tier 2: ETH (First Expansion)

**Status:** Add after 4-6 weeks BTC stability

| Attribute | Value |
|-----------|-------|
| Target allocation | 25-35% of portfolio |
| Funding profile | Slightly higher yield |
| Avg funding (normal) | 0.012-0.018%/8hr |
| Volatility | Medium |
| Liquidity | Deep |
| Role | Yield enhancement |

**Trigger to add:** 
- BTC position stable for 4+ weeks
- Bot monitoring operational
- Confident in delta management

**Implementation:**
- Add $10-15k ETH position
- Same 70/30 structure
- Separate tracking in bot

### Tier 3: SOL (Yield Optimization)

**Status:** Add after ETH stable for 4+ weeks

| Attribute | Value |
|-----------|-------|
| Target allocation | 10-15% of portfolio |
| Funding profile | Higher yield, more variable |
| Avg funding (normal) | 0.015-0.025%/8hr |
| Avg funding (bull) | 0.05-0.15%/8hr |
| Volatility | Higher |
| Liquidity | Good but thinner |
| Role | Yield boost, accepts more variance |

**Trigger to add:**
- ETH position stable for 4+ weeks
- Comfortable with multi-asset management
- Understand SOL funding dynamics

**Risk note:** SOL has more frequent negative funding periods and higher volatility. Position size accordingly.

### Tier 4: Additional Assets (Future Consideration)

Potential additions based on funding opportunity and liquidity:

| Asset | Consideration | Notes |
|-------|---------------|-------|
| XRP | If funding consistently positive | Regulatory uncertainty |
| AVAX | Good funding history | Thinner liquidity |
| ARB | L2 narrative plays | Newer, less data |
| DOGE | High funding during memes | Very volatile |
| LINK | Moderate funding | Oracle narrative |

**Criteria for adding new asset:**
1. Hyperliquid liquidity sufficient (>$10M daily volume)
2. 30-day average funding positive
3. Historical data shows manageable negative periods
4. Coinbase listing (for spot leg)
5. Position size ≤15% of portfolio

---

## Capital Deployment Plan

### Phase 1: BTC Foundation (Weeks 1-6)

**Week 1:**
| Action | Amount |
|--------|--------|
| Fund Hyperliquid | $3,000 USDC |
| Open BTC short | $3,000 notional |
| BTC hedged | $6,000 total position |
| BTC unhedged | ~$22,000 (existing) |

**Weeks 2-4:**
| Action | Amount |
|--------|--------|
| Add to Hyperliquid | $7,000 USDC |
| Scale BTC short | $10,000 notional |
| Rebalance hedge ratio | Target 70/30 |

**Week 4-6 Target State:**
| Component | Amount |
|-----------|--------|
| BTC Hedged | $31,500 (70%) |
| BTC Unhedged | $13,500 (30%) |
| **Total BTC exposure** | **$45,000** |
| Hyperliquid margin | $15,750 |

### Phase 2: Add ETH (Weeks 6-12)

**Prerequisites:**
- [ ] BTC position running 4+ weeks
- [ ] Funding payments as expected
- [ ] Delta drift managed
- [ ] Bot operational

**Deployment:**
| Action | Amount |
|--------|--------|
| Purchase ETH spot | $15,000 |
| Fund additional to HL | $5,250 |
| Open ETH short | $10,500 notional |

**Phase 2 Target State:**
| Asset | Hedged | Unhedged | Total |
|-------|--------|----------|-------|
| BTC | $31,500 | $13,500 | $45,000 |
| ETH | $10,500 | $4,500 | $15,000 |
| **Total** | **$42,000** | **$18,000** | **$60,000** |

### Phase 3: Add SOL (Months 3-6)

**Prerequisites:**
- [ ] ETH position stable 4+ weeks
- [ ] Multi-asset bot handling confirmed
- [ ] SOL funding analysis complete

**Deployment:**
| Action | Amount |
|--------|--------|
| Purchase SOL spot | $7,500 |
| Fund additional to HL | $2,625 |
| Open SOL short | $5,250 notional |

**Phase 3 Target State:**
| Asset | Allocation | Hedged | Unhedged | Total |
|-------|------------|--------|----------|-------|
| BTC | 55% | $27,720 | $11,880 | $39,600 |
| ETH | 30% | $15,120 | $6,480 | $21,600 |
| SOL | 15% | $7,560 | $3,240 | $10,800 |
| **Total** | **100%** | **$50,400** | **$21,600** | **$72,000** |

---

## Expected Returns by Phase

### Phase 1: BTC Only ($45k)

| Scenario | Monthly Funding | BTC Exposure | Total Monthly |
|----------|-----------------|--------------|---------------|
| Baseline | $460 | Variable | $460 + BTC |
| Bull | $980 | Variable | $980 + BTC |

### Phase 2: BTC + ETH ($60k)

| Scenario | BTC Funding | ETH Funding | Total Monthly |
|----------|-------------|-------------|---------------|
| Baseline | $460 | $170 | $630 + price |
| Bull | $980 | $565 | $1,545 + price |

### Phase 3: BTC + ETH + SOL ($72k)

| Scenario | BTC | ETH | SOL | Total Monthly |
|----------|-----|-----|-----|---------------|
| Baseline | $410 | $220 | $115 | $745 + price |
| Bull | $870 | $730 | $540 | $2,140 + price |

**Diversification benefit:** Higher total yield due to altcoin funding premiums, especially during bull markets.

---

## Monthly Contribution Strategy

**$200/month allocated proportionally:**

| Phase | BTC | ETH | SOL |
|-------|-----|-----|-----|
| Phase 1 | $200 (100%) | — | — |
| Phase 2 | $120 (60%) | $80 (40%) | — |
| Phase 3 | $110 (55%) | $60 (30%) | $30 (15%) |

**Contribution deployment:**
- 70% to hedged position (add to Hyperliquid + spot)
- 30% to unhedged (spot only)

---

## Risk Management by Asset

### Position Limits

| Asset | Max % of Portfolio | Max Absolute | Rationale |
|-------|-------------------|--------------|-----------|
| BTC | 70% | None | Foundation asset |
| ETH | 40% | $50k | Established, liquid |
| SOL | 20% | $25k | Higher volatility |
| Other | 15% | $15k | Newer/riskier |

### Funding Thresholds

| Asset | Min Funding to Enter | Exit Trigger |
|-------|---------------------|--------------|
| BTC | 0.005%/8hr | -0.01% sustained 48hr |
| ETH | 0.005%/8hr | -0.01% sustained 48hr |
| SOL | 0.008%/8hr | -0.015% sustained 24hr |

SOL has tighter exit trigger due to higher variance.

### Rebalancing Triggers

| Condition | Action |
|-----------|--------|
| Asset drift >5% from target | Rebalance |
| Hedge ratio drift >10% | Adjust hedge |
| Single asset >70% of portfolio | Reduce / diversify |
| New asset opportunity | Evaluate addition |

---

## Platform Diversification (Future)

Current: Coinbase (spot) + Hyperliquid (perp)

**Future expansion for risk reduction:**

| Platform | Role | When to Add |
|----------|------|-------------|
| Kraken | Secondary spot | If Coinbase issues |
| dYdX | Secondary perp | When portfolio >$75k |
| GMX | Tertiary perp | For specific assets |

**Target:** No single platform holds >40% of total capital.

---

## Long-Term Projections

### 5-Year Trajectory (Conservative BTC +10%/yr)

| Year | Portfolio | Monthly Yield | BTC Gains | Total Value |
|------|-----------|---------------|-----------|-------------|
| 0 | $45,000 | — | — | $45,000 |
| 1 | $60,000 | $630 | +$1,800 | $72,000 |
| 2 | $72,000 | $850 | +$2,200 | $98,000 |
| 3 | $98,000 | $1,150 | +$2,950 | $132,000 |
| 4 | $132,000 | $1,550 | +$3,950 | $176,000 |
| 5 | $176,000 | $2,070 | +$5,300 | $234,000 |

### 5-Year Trajectory (Moderate BTC +20%/yr)

| Year | Portfolio | Monthly Yield | BTC Gains | Total Value |
|------|-----------|---------------|-----------|-------------|
| 0 | $45,000 | — | — | $45,000 |
| 1 | $60,000 | $630 | +$3,600 | $78,000 |
| 2 | $78,000 | $920 | +$4,700 | $112,000 |
| 3 | $112,000 | $1,320 | +$6,700 | $162,000 |
| 4 | $162,000 | $1,910 | +$9,700 | $238,000 |
| 5 | $238,000 | $2,800 | +$14,300 | $350,000 |

**With $200/mo contributions:** Add ~$35-40k to these figures.

---

## Success Metrics

### Phase 1 (BTC)
- [ ] First funding payment received
- [ ] Delta within 5% for 2 weeks
- [ ] Bot monitoring operational
- [ ] No unexpected losses

### Phase 2 (Add ETH)
- [ ] ETH position opened
- [ ] Multi-asset tracking working
- [ ] Combined funding meets expectations
- [ ] Rebalancing executed successfully

### Phase 3 (Add SOL)
- [ ] SOL position opened
- [ ] Higher funding captured during spikes
- [ ] Negative funding periods managed
- [ ] Portfolio allocation balanced

### Steady State
- [ ] 3+ assets running smoothly
- [ ] Monthly yield >$1,000
- [ ] Consistent contributions reinvested
- [ ] Annual review and rebalancing

---

## Decision Framework

### Adding New Assets

**Evaluate:**
1. Is 30-day avg funding positive and attractive?
2. Is Hyperliquid liquidity sufficient?
3. Is Coinbase spot available?
4. Does it improve portfolio yield or diversification?
5. Can the bot handle another asset?

**If yes to all:** Add at ≤15% allocation, monitor for 4 weeks.

### Increasing Position Size

**Evaluate:**
1. Has current position been stable 4+ weeks?
2. Is additional capital available?
3. Does this maintain platform diversification?
4. Is hedge ratio still 70/30?

**If yes to all:** Scale up incrementally.

### Reducing Exposure

**Triggers:**
- Sustained negative funding (>1 week)
- Platform security concerns
- Personal liquidity needs
- Better opportunity elsewhere

**Process:** Unwind hedge first (close perp, keep spot), then decide on spot.

---

## Summary

**The Strategy:**
- 70% hedged for consistent yield
- 30% unhedged for crypto upside
- Multi-asset for diversification and yield enhancement
- Monthly contributions to accelerate compounding

**The Path:**
1. BTC foundation (now)
2. Add ETH (month 2-3)
3. Add SOL (month 4-6)
4. Evaluate additional assets (ongoing)

**The Goal:**
- Year 1: $70-80k portfolio, ~$700/mo yield
- Year 3: $130-160k portfolio, ~$1,500/mo yield  
- Year 5: $230-350k portfolio, ~$2,500+/mo yield

**The Edge:**
- Funding yield provides downside floor
- Unhedged exposure captures crypto upside
- Diversification smooths returns
- Time and compounding do the work
