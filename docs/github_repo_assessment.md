# Funding Rate Arbitrage Bot: GitHub Repository Assessment

## Executive Summary

| Approach | Time to Deploy | Complexity | Fit for Your Use Case |
|----------|---------------|------------|----------------------|
| **Hummingbot** | 1-2 days | Low | ⭐⭐⭐⭐ Best for quick start |
| **CCXT + Custom** | 3-5 days | Medium | ⭐⭐⭐⭐⭐ Best for long-term |
| **Hyperliquid SDK + Custom** | 5-7 days | Medium-High | ⭐⭐⭐ More control, more work |
| **Clone Existing Bot** | 2-4 days | Medium | ⭐⭐⭐ Mixed quality |

**Recommendation:** Start with **CCXT** as your unified connector layer. It supports both Coinbase and Hyperliquid with identical API patterns, dramatically simplifying your codebase and future exchange expansion.

---

## Option 1: Hummingbot (Fastest to Deploy)

### Repository
```
https://github.com/hummingbot/hummingbot
```

### What It Is
Full-featured open-source trading bot framework with built-in funding rate arbitrage strategy (`v2_funding_rate_arb`).

### Pros
- **Ready-made funding rate arb strategy** — literally built for your use case
- **Hyperliquid connector exists** — already integrated
- **Active development** — 15.7k stars, regular updates
- **Docker deployment** — `docker compose up` and you're running
- **Multi-exchange support** — 40+ exchanges including Coinbase, Hyperliquid

### Cons
- **Known bugs with Hyperliquid** — GitHub issues show double-fill bugs on position close, PnL tracking issues
- **Heavy framework** — lots of code you don't need
- **Cython dependency** — can be tricky to modify
- **Learning curve** — their configuration system takes time to learn

### Relevant Code
```
hummingbot/
├── connector/exchange/hyperliquid_perpetual/
├── strategy/funding_rate_arbitrage/
└── scripts/v2_funding_rate_arb_example.py
```

### Deployment
```bash
git clone https://github.com/hummingbot/hummingbot.git
cd hummingbot
docker compose up -d
docker attach hummingbot
# Then: connect hyperliquid_perpetual, connect coinbase
# Then: create -> v2_funding_rate_arb
```

### Verdict
**Good for validation, not long-term.** Use Hummingbot to prove the concept works in 1-2 days. But the bugs and complexity make it less ideal for production. You'd likely rewrite anyway.

---

## Option 2: CCXT (Recommended Foundation)

### Repository
```
https://github.com/ccxt/ccxt
```

### What It Is
Unified API library supporting 108+ exchanges with identical interface. Not a bot—a connector layer you build on.

### Pros
- **Unified API** — same code works for Coinbase AND Hyperliquid
- **Hyperliquid support** — full perpetual support including funding rates
- **Coinbase support** — Advanced Trade API
- **Massive community** — 35k+ stars, heavily battle-tested
- **Future-proof** — adding dYdX, Bybit, etc. is trivial
- **Well-documented** — extensive examples

### Cons
- **Not a complete bot** — you build the strategy logic yourself
- **Builder fee** — 1 bps fee through CCXT (can be disabled)

### Key Features for Your Use Case
```python
import ccxt

# Same API for both exchanges
hyperliquid = ccxt.hyperliquid({
    'privateKey': '0x...',
    'walletAddress': '0x...',
})

coinbase = ccxt.coinbase({
    'apiKey': '...',
    'secret': '...',
})

# Fetch funding rate (Hyperliquid)
funding = hyperliquid.fetch_funding_rate('BTC/USDC:USDC')
print(funding['fundingRate'])

# Fetch balance (both)
hl_balance = hyperliquid.fetch_balance()
cb_balance = coinbase.fetch_balance()

# Create orders (both)
hyperliquid.create_market_sell_order('BTC/USDC:USDC', 0.1)  # Short perp
coinbase.create_market_buy_order('BTC/USD', 0.1)            # Long spot
```

### Why This is Best for You
1. **Claude Code friendly** — clean Python, well-documented
2. **Matches your expansion plan** — adding ETH, SOL, dYdX is just config
3. **Your custom logic** — you control delta calc, rebalancing, alerts
4. **No framework bloat** — only what you need

### Deployment
```bash
pip install ccxt
# Then build your strategy on top
```

---

## Option 3: Hyperliquid Official SDK

### Repository
```
https://github.com/hyperliquid-dex/hyperliquid-python-sdk
```

### What It Is
Official Python SDK from Hyperliquid team.

### Pros
- **Official** — maintained by Hyperliquid
- **Complete** — all API endpoints
- **Examples included** — basic_order.py, basic_adding.py, etc.
- **Testnet support** — easy to test without real funds

### Cons
- **Hyperliquid only** — need separate Coinbase connector
- **Lower level** — more boilerplate than CCXT
- **Requires Python 3.10** — specific version dependency

### Key Code
```python
from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants

# Read operations
info = Info(constants.MAINNET_API_URL, skip_ws=True)
user_state = info.user_state("0x...")
funding = info.funding_history("BTC", start_time)

# Trade operations
exchange = Exchange(wallet, constants.MAINNET_API_URL)
exchange.market_open("BTC", is_buy=False, sz=0.1)  # Short
```

### Verdict
**Use if CCXT has issues.** The official SDK is more direct but requires more glue code. CCXT wraps this anyway.

---

## Option 4: Clone Existing Funding Rate Bot

### Best Candidates

#### ksmit323/funding-rate-arbitrage
```
https://github.com/ksmit323/funding-rate-arbitrage
```
- Hackathon winner, multi-DEX support
- Includes Hyperliquid, Orderly, ApexPro
- **Issue:** Designed for DEX-to-DEX arb, not spot-perp
- **Verdict:** Good reference code, not directly usable

#### aoki-h-jp/funding-rate-arbitrage
```
https://github.com/aoki-h-jp/funding-rate-arbitrage
```
- Scans funding rates across CEXs
- Clean Python, good structure
- **Issue:** Detection only, no execution
- **Verdict:** Useful for funding rate monitoring module

#### hamood1337/CryptoFundingArb
```
https://github.com/hamood1337/CryptoFundingArb
```
- Scans Hyperliquid, Binance, Bybit, etc.
- Visualizes arbitrage opportunities
- **Issue:** Monitoring only, no trading
- **Verdict:** Good for funding rate dashboard

#### Chonz-dot/hummingbot-strategies
```
https://github.com/Chonz-dot/hummingbot-strategies
```
- Contains `funds_rate_arb.py`
- Built for Hummingbot framework
- **Verdict:** Good reference if using Hummingbot

### Verdict
**None are plug-and-play for your use case.** They're either:
- DEX-to-DEX focused (not spot-perp)
- Monitoring only (no execution)
- Framework-dependent (Hummingbot)

Better to build on CCXT with these as references.

---

## Recommended Hybrid Approach

### Architecture
```
┌─────────────────────────────────────────────────────────┐
│                    YOUR BOT                             │
├─────────────────────────────────────────────────────────┤
│  Strategy Logic (custom)                                │
│  ├── Delta calculator                                   │
│  ├── Funding monitor                                    │
│  ├── Rebalancer                                         │
│  └── Alert system                                       │
├─────────────────────────────────────────────────────────┤
│  CCXT (unified connector layer)                         │
│  ├── ccxt.hyperliquid (perp)                           │
│  └── ccxt.coinbase (spot)                              │
└─────────────────────────────────────────────────────────┘
```

### What to Clone/Reference

| Component | Source | Use |
|-----------|--------|-----|
| **Connector layer** | CCXT | Use directly |
| **Funding rate queries** | aoki-h-jp/funding-rate-arbitrage | Reference for data structures |
| **Strategy patterns** | Hummingbot v2_funding_rate_arb | Reference for logic flow |
| **Hyperliquid specifics** | Official SDK examples | Reference for edge cases |

### Implementation Plan

**Day 1: Setup**
```bash
pip install ccxt python-dotenv aiosqlite apscheduler
```
- Configure CCXT for both exchanges
- Test basic queries (balance, price, funding rate)

**Day 2: Core Modules**
- Port funding rate monitoring from aoki-h-jp
- Build position tracker using CCXT unified balance
- Build delta calculator

**Day 3: Integration**
- Main loop with scheduler
- Discord alerts (you have this)
- SQLite logging

**Day 4: Testing**
- Testnet on Hyperliquid
- Paper positions on Coinbase
- Verify all data flows

**Day 5: Go Live**
- Small position ($3k)
- Monitor closely
- Iterate

---

## Code Starting Point

### Minimal CCXT-Based Bot Skeleton

```python
import ccxt
import asyncio
from datetime import datetime

class FundingArbBot:
    def __init__(self, config):
        # Initialize exchanges via CCXT
        self.hyperliquid = ccxt.hyperliquid({
            'privateKey': config['hl_private_key'],
            'walletAddress': config['hl_wallet'],
        })
        
        self.coinbase = ccxt.coinbase({
            'apiKey': config['cb_api_key'],
            'secret': config['cb_secret'],
        })
        
    async def get_funding_rate(self, symbol='BTC/USDC:USDC'):
        """Get current funding rate from Hyperliquid"""
        funding = self.hyperliquid.fetch_funding_rate(symbol)
        return {
            'rate': float(funding['fundingRate']),
            'next_time': funding['fundingTimestamp'],
            'symbol': symbol
        }
    
    async def get_positions(self):
        """Get positions from both exchanges"""
        hl_balance = self.hyperliquid.fetch_balance()
        cb_balance = self.coinbase.fetch_balance()
        
        # Get perp position
        positions = self.hyperliquid.fetch_positions(['BTC/USDC:USDC'])
        perp_size = float(positions[0]['contracts']) if positions else 0
        
        return {
            'spot': {
                'btc': float(cb_balance.get('BTC', {}).get('total', 0)),
                'usd_value': float(cb_balance.get('BTC', {}).get('total', 0)) * self.get_btc_price()
            },
            'perp': {
                'size': perp_size,
                'notional': abs(perp_size) * self.get_btc_price()
            }
        }
    
    def calculate_delta(self, positions):
        """Calculate hedge delta"""
        spot_value = positions['spot']['usd_value']
        perp_notional = positions['perp']['notional']
        perp_direction = -1 if positions['perp']['size'] < 0 else 1
        
        net_delta = spot_value + (perp_notional * perp_direction)
        drift_pct = (net_delta / spot_value * 100) if spot_value > 0 else 0
        
        return {
            'net_delta': net_delta,
            'drift_pct': drift_pct,
            'needs_rebalance': abs(drift_pct) > 5.0
        }
    
    async def run(self):
        """Main loop"""
        while True:
            try:
                funding = await self.get_funding_rate()
                positions = await self.get_positions()
                delta = self.calculate_delta(positions)
                
                print(f"[{datetime.now()}] Funding: {funding['rate']:.4%}, Delta: ${delta['net_delta']:.2f} ({delta['drift_pct']:.2f}%)")
                
                if delta['needs_rebalance']:
                    await self.send_alert(f"Delta drift: {delta['drift_pct']:.2f}%")
                
                await asyncio.sleep(60)  # Check every minute
                
            except Exception as e:
                print(f"Error: {e}")
                await asyncio.sleep(10)

# Usage
config = {
    'hl_private_key': '0x...',
    'hl_wallet': '0x...',
    'cb_api_key': '...',
    'cb_secret': '...',
}
bot = FundingArbBot(config)
asyncio.run(bot.run())
```

This skeleton is ~80 lines and gives you the core structure. Claude Code can expand each method.

---

## Quick Start Commands

```bash
# 1. Create project
mkdir funding_arb && cd funding_arb
python -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install ccxt python-dotenv aiosqlite apscheduler discord-webhook

# 3. Clone reference repos for study
git clone --depth 1 https://github.com/aoki-h-jp/funding-rate-arbitrage refs/funding-rate
git clone --depth 1 https://github.com/hyperliquid-dex/hyperliquid-python-sdk refs/hl-sdk

# 4. Test CCXT connection
python -c "import ccxt; print(ccxt.hyperliquid().fetch_funding_rate('BTC/USDC:USDC'))"
```

---

## Summary

| Decision | Recommendation |
|----------|----------------|
| **Connector library** | CCXT (unified API) |
| **Bot framework** | Build custom (not Hummingbot) |
| **Reference code** | aoki-h-jp for funding, HL SDK for examples |
| **Deployment** | Your existing VPS, simple Python |
| **Timeline** | 3-5 days to functional bot |

**Key insight:** The existing repos solve pieces of the puzzle but none match your exact use case (Coinbase spot + Hyperliquid perp, US-accessible, 70/30 hedge). Building on CCXT with these as references is faster than fighting with Hummingbot bugs or adapting DEX-DEX bots.
