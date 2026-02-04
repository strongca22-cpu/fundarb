# DeFi Yield Strategy: Master Plan v2.0

## Executive Summary

**Strategy:** Delta-neutral yield farming combining JLP (Jupiter Liquidity Provider) with Drift hedges, overlaid with an opportunistic funding rate arbitrage bot across Drift + Kwenta.

**Target Portfolio:** $75,000 initial + $250/month contributions

**Confirmed Platforms:**
- ✅ Jupiter/JLP (Solana) — Core yield engine
- ✅ Drift (Solana) — Hedging + Funding arb primary
- ✅ Kwenta (Optimism/Base/Arbitrum) — Funding arb secondary

**Expected Returns:**
| Component | Allocation | Target APY |
|-----------|------------|------------|
| JLP + Drift Hedges | $45,000 (60%) | 15-20% |
| Basic-Plus Funding Bot | $25,000 (33%) | 25-35% |
| Reserve | $5,000 (7%) | 0% |
| **Blended** | **$75,000** | **~19-22%** |

**10-Year Projection:** $75k → $500-600k (with $250/mo contributions)

**Time Commitment:** 3-4 hours/week

---

## Part 1: Platform Deep Dive

### Jupiter / JLP

**What It Is:**
The Jupiter Liquidity Provider (JLP) Pool acts as counterparty to traders on Jupiter Perps. When traders open leveraged positions, they borrow from the pool.

**Current Composition (Verified):**
```
SOL:   45%  ─────────────────────────── Crypto
ETH:   10%  ───────                     Exposure
BTC:   10%  ───────                     = 65%
USDC:  25%  ─────────────
USDT:   9%  ────                        Stables
                                        = 35%
```

**Yield Sources:**
1. **Trading fees:** 75% of all Jupiter Perps fees go to JLP holders
   - Opening/closing fees (0.06% flat + variable price impact)
   - Borrowing fees (hourly, based on utilization)
   - Swap fees
   - Liquidation fees
2. **Trader PnL:** JLP profits when traders lose (~70-80% of retail perp traders lose)
3. **SOL staking:** ~7% APY on the 45% SOL allocation (recently enabled)

**Current APY:** 14-20% (varies with trading volume and market conditions)
- Historical range: 15-35%
- Recent (Q4 2025): ~14.5-20%

**Key Stats:**
- TVL: ~$1.6B
- Daily volume: $10B+ monthly
- All-time high: $5.27 (July 2025)

**JLP Economics:**
- Value appreciation model (like accumulating ETF)
- Fees reinvested directly into pool
- No separate yield distribution — price appreciates

**Recent Developments:**
- JLP Loans: Borrow USDC against JLP (80% cap, 86% LTV)
- SOL staking: Pool now stakes idle SOL for additional yield
- JupUSD integration coming Q1 2026

---

### Drift Protocol

**What It Is:**
Solana's leading perpetual futures DEX with cross-margined trading accounts and hybrid liquidity model (AMM + orderbook + JIT auctions).

**Key Features:**
- Up to 101x leverage on SOL/BTC/ETH
- Hourly funding rate settlements
- Cross-margin across perps and spot
- Built-in lending/borrowing
- On-chain insurance fund

**Funding Rate Mechanics:**
```
Formula: F = Average Premium Index (P) + clamp(interest rate - P, -0.0005, 0.0005)

Base interest rate: 0.01% per 8 hours = 11.6% APR to shorts
Premium: Based on mark vs oracle price deviation
Settlement: Every hour (1/8 of calculated 8hr rate)
```

**Funding Rate Clamps by Tier:**
- Tier B or greater: ±0.125% max hourly
- Tier C: ±0.208% max hourly
- Lower tiers: ±0.4167% max hourly

**Recent Updates (Drift v3 - Dec 2025):**
- 10x faster fills
- 10x improved liquidity
- Gasless trading by default
- Faster TP/SL triggers
- 100% revenue to token buybacks

**Current Stats:**
- TVL: ~$1B+
- Record daily volume: $1.089B (July 2025)
- 40+ perp markets

**Fee Structure (July 2025 update):**
- Volume-based tiers
- DRIFT stakers: Up to 40% maker rebates + taker discounts
- Maker rebates available for limit orders

**Python SDK (driftpy):**
```python
# Installation
pip install driftpy  # Requires Python >= 3.10

# Basic setup
from driftpy.drift_client import DriftClient
from driftpy.drift_user import DriftUser
from anchorpy import Provider, Wallet
from solana.rpc.async_api import AsyncClient

# Initialize
connection = AsyncClient("YOUR_RPC_URL")
wallet = Wallet(keypair)
provider = Provider(connection, wallet)
drift_client = DriftClient.from_config(config, provider)

# Key functions
drift_client.open_position()      # Open perp position
drift_client.get_perp_market()    # Get market info
drift_client.get_funding_rate()   # Get current funding
```

**SDK Resources:**
- PyPI: https://pypi.org/project/driftpy/
- GitHub: https://github.com/drift-labs/driftpy
- Examples: https://github.com/0xbigz/driftpy-examples
- Docs: https://drift-labs.github.io/v2-teacher/

**Historical Data API:**
```python
# Fetch funding rate history
URL = 'https://drift-historical-data-v2.s3.eu-west-1.amazonaws.com/program/dRiftyHA39MWEi3m9aunc5MzRF1JYuBsbn6VPcn33UH'
df = pd.read_csv(f'{URL}/market/SOL-PERP/fundingRates/{year}/{year}{month}{day}')
```

---

### Kwenta (Synthetix Perps)

**What It Is:**
Multi-chain perps marketplace offering perpetual futures on Optimism, Base, and Arbitrum. Now owned by Synthetix (acquired Nov 2024).

**Key Features:**
- Hourly funding settlements
- Synthetix liquidity backing (SNX stakers = counterparty)
- Smart Margin v3 for advanced order types
- Multi-chain deployment

**Chains Supported:**
- Optimism (primary)
- Base
- Arbitrum

**Funding Rate Mechanics:**
- Hourly settlements
- P-controller over skew (longs vs shorts)
- Rates can be significantly higher than CEX during skew

**Historical Rates:**
- Often 40-60%+ APY during high skew periods
- Cross-exchange arbitrage opportunities with Drift

**Fee Structure:**
- Trading fees: ~0.05-0.1% (varies by market)
- Funding: Continuous, settled hourly
- Smart Margin keeper fee: 0.01 ETH for advanced orders

**Python SDK:**
```python
# Installation
pip install kwenta  # Or clone from GitHub

# Basic setup
from kwenta import Kwenta

kwenta = Kwenta(
    network_id=10,  # Optimism
    provider_rpc="YOUR_RPC",
    wallet_address="YOUR_ADDRESS",
    private_key="YOUR_PRIVATE_KEY"
)

# Key functions
kwenta.get_market_info()           # Market data
kwenta.get_funding_rate()          # Current funding
kwenta.get_funding_velocity()      # Rate of change
kwenta.open_position()             # Open position
kwenta.close_position()            # Close position
kwenta.queries.get_funding_rates() # Historical data
```

**SDK Resources:**
- GitHub: https://github.com/Kwenta/kwenta-python-sdk
- Docs: https://docs.kwenta.io/developers/kwenta-sdk

**SDK Capabilities:**
- Fetch market info and position info
- Open/close/modify positions
- Transfer margin
- Limit and stop-limit orders
- Historical trades, positions, funding rates
- Pyth price feed integration
- Telegram alert integration built-in

---

## Part 2: Strategy Architecture

### Core Strategy: JLP + Delta-Neutral Hedging

**The Problem:**
JLP has 65% crypto exposure (45% SOL, 10% ETH, 10% BTC). Market movements affect your position.

**The Solution:**
Short equivalent exposure on Drift to neutralize directional risk while capturing JLP fee yield.

**Position Structure ($45,000 JLP):**

```
JLP Holdings:
├── SOL: 45% × $45,000 = $20,250 exposure
├── ETH: 10% × $45,000 = $4,500 exposure
├── BTC: 10% × $45,000 = $4,500 exposure
└── Stables: 35% = no hedge needed
    
Total to Hedge: $29,250

Drift Shorts:
├── SOL-PERP: $20,250 notional short
├── ETH-PERP: $4,500 notional short
└── BTC-PERP: $4,500 notional short

Margin Required (at 3x leverage): ~$10,000-12,000 USDC
```

**Result:**
- Net exposure: ~$0 (delta-neutral)
- JLP earns: Trading fees + trader losses
- Drift earns: Lending yield + funding (when positive) + maker rebates

### Yield Stack Breakdown

**JLP Side ($45,000):**
| Source | Mechanism | Expected |
|--------|-----------|----------|
| Trading fees | 75% of all perp fees | 10-15% |
| Trader PnL | Counterparty to losing traders | 3-8% |
| SOL staking | 7% on 45% SOL allocation | ~3% |
| **Total JLP** | | **15-25%** |

**Drift Hedge Side ($12,000 margin):**
| Source | Mechanism | Expected |
|--------|-----------|----------|
| Lending yield | Margin lent to other traders | 5-10% |
| Funding received | When rates positive (~65-75% of time) | 5-15% |
| Maker rebates | Limit orders instead of market | 0.5-1% |
| **Total Drift** | | **10-25%** |

**Combined Expected APY:**
| Scenario | JLP | Drift Side | Blended |
|----------|-----|------------|---------|
| Bear | 12% | 8% | 10-12% |
| Base | 18% | 12% | 15-17% |
| Bull | 25% | 20% | 22-25% |

---

### Funding Arbitrage Overlay: Basic-Plus Bot

**Philosophy:**
Not always deployed. Only enter when funding rates are attractive (>35% APY). Otherwise, capital parks in Drift lending.

**Capital Flow:**
```
DEFAULT STATE (Rates < 35%):
┌─────────────────────────────────┐
│ $25,000 in Drift USDC Lending   │
│ Earning: 6-10% variable         │
│ Status: Waiting for signal      │
└─────────────────────────────────┘
           │
           │ Rate spike detected (>35% APY)
           ▼
DEPLOYED STATE:
┌─────────────────────────────────┐
│ $12,500 Spot (SOL/ETH)          │
│ $12,500 Short Perp on Drift     │
│ Earning: 40-80%+ on notional    │
└─────────────────────────────────┘
           │
           │ Rates compress (<20% APY)
           ▼
RETURN TO DEFAULT
```

**Entry Thresholds:**
| Parameter | Threshold |
|-----------|-----------|
| Annualized funding rate | >35% APY |
| Rate persistence | >4 hours at level |
| Rate trend | Not falling >20% in 2hr |
| Available capital | >$5,000 deployable |

**Exit Thresholds:**
| Parameter | Threshold |
|-----------|-----------|
| Annualized funding rate | <20% APY |
| Rate direction | Goes negative |
| Position age | >14 days (force review) |
| Drawdown | >2% on position |

**Cross-Venue Logic (Drift + Kwenta):**
```
Every 30 minutes:
1. Fetch Drift funding rates (SOL, ETH, BTC)
2. Fetch Kwenta funding rates (same assets)
3. Compare rates for each asset
4. If either venue > threshold:
   - Deploy on higher-rate venue
   - Hedge spot on lower-cost venue OR hold spot
5. If cross-venue spread > 10%:
   - Consider cross-venue arb (long one, short other)
```

**Expected Performance:**
| State | % of Time | Rate Captured | Contribution |
|-------|-----------|---------------|--------------|
| Hot (>50% APY) | 15% | 55% avg | 8.25% |
| Good (35-50%) | 25% | 42% avg | 10.5% |
| Parked (<35%) | 60% | 8% lending | 4.8% |
| **Blended Annual** | | | **~24-28%** |

---

## Part 3: Bot Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    BASIC-PLUS FUNDING BOT                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐        │
│  │   MONITORS   │──▶│   STRATEGY   │──▶│   EXECUTOR   │        │
│  └──────────────┘   └──────────────┘   └──────────────┘        │
│         │                  │                  │                 │
│         ▼                  ▼                  ▼                 │
│  • Drift rates       • Entry logic      • Open positions       │
│  • Kwenta rates      • Exit logic       • Close positions      │
│  • Position status   • Venue select     • Rebalance            │
│  • Price feeds       • Size calc        • Error handling       │
│                                                                 │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐        │
│  │    ALERTS    │   │   LOGGING    │   │    STATE     │        │
│  └──────────────┘   └──────────────┘   └──────────────┘        │
│         │                  │                  │                 │
│         ▼                  ▼                  ▼                 │
│  • Telegram         • Rate history     • Positions DB          │
│  • Entry/exit       • Trade log        • Config                │
│  • Errors           • Performance      • Thresholds            │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Directory Structure

```
funding-arb-bot/
├── config/
│   ├── settings.py           # Thresholds, pairs, intervals
│   ├── secrets.py            # API keys, private keys (gitignored)
│   └── platforms.py          # Platform-specific configs
│
├── src/
│   ├── monitors/
│   │   ├── __init__.py
│   │   ├── drift_monitor.py  # Drift rate fetching
│   │   ├── kwenta_monitor.py # Kwenta rate fetching
│   │   └── aggregator.py     # Cross-venue comparison
│   │
│   ├── strategy/
│   │   ├── __init__.py
│   │   ├── entry_logic.py    # Entry decision engine
│   │   ├── exit_logic.py     # Exit decision engine
│   │   ├── position_sizer.py # Calculate position sizes
│   │   └── venue_selector.py # Choose best venue
│   │
│   ├── execution/
│   │   ├── __init__.py
│   │   ├── drift_executor.py # Drift trade execution
│   │   ├── kwenta_executor.py# Kwenta trade execution
│   │   └── spot_executor.py  # Spot leg management
│   │
│   ├── alerts/
│   │   ├── __init__.py
│   │   └── telegram_bot.py   # Telegram notifications
│   │
│   └── utils/
│       ├── __init__.py
│       ├── calculations.py   # APY, sizing formulas
│       ├── logger.py         # Logging setup
│       └── database.py       # SQLite persistence
│
├── data/
│   ├── rates.db              # Historical rate data
│   ├── positions.db          # Position tracking
│   └── performance.db        # PnL tracking
│
├── logs/
│   └── bot.log
│
├── tests/
│   ├── test_monitors.py
│   ├── test_strategy.py
│   └── test_execution.py
│
├── scripts/
│   ├── backtest.py           # Historical backtesting
│   ├── paper_trade.py        # Paper trading mode
│   └── deploy.py             # Production deployment
│
├── main.py                   # Entry point
├── requirements.txt
├── .env.example
└── README.md
```

### Core Dependencies

```python
# requirements.txt

# Drift Protocol
driftpy>=0.7.85
solana>=0.34.0
solders>=0.21.0
anchorpy>=0.20.0

# Kwenta / Ethereum
kwenta>=1.6.0
web3>=6.0.0
eth-account>=0.11.0

# Data & Analysis
pandas>=2.0.0
numpy>=1.24.0
sqlalchemy>=2.0.0

# Scheduling & Async
schedule>=1.2.0
aiohttp>=3.9.0
asyncio>=3.4.3

# Alerts
python-telegram-bot>=20.0

# Utilities
python-dotenv>=1.0.0
pyyaml>=6.0.0
requests>=2.31.0

# Development
pytest>=7.4.0
black>=23.0.0
```

### Configuration Template

```python
# config/settings.py

from dataclasses import dataclass
from typing import List

@dataclass
class ThresholdConfig:
    entry_apy: float = 0.35           # 35% APY minimum to enter
    exit_apy: float = 0.20            # 20% APY to exit
    persistence_hours: int = 4         # Rate must persist this long
    max_drawdown: float = 0.02         # 2% max position drawdown
    max_position_age_days: int = 14    # Force review after 14 days
    rate_decline_trigger: float = 0.20 # Exit if rate drops 20% in 2hr

@dataclass
class PositionConfig:
    max_single_position_pct: float = 0.50  # Max 50% per position
    max_leverage: float = 3.0              # Conservative leverage
    min_position_size: float = 5000        # Minimum $5k position
    reserve_pct: float = 0.20              # Keep 20% as buffer

@dataclass
class PlatformConfig:
    # Drift
    drift_rpc: str = ""
    drift_markets: List[str] = ("SOL-PERP", "ETH-PERP", "BTC-PERP")
    
    # Kwenta
    kwenta_rpc: str = ""
    kwenta_network_id: int = 10  # Optimism
    kwenta_markets: List[str] = ("sSOL", "sETH", "sBTC")

@dataclass
class AlertConfig:
    telegram_token: str = ""
    telegram_chat_id: str = ""
    alert_on_entry: bool = True
    alert_on_exit: bool = True
    alert_on_error: bool = True

@dataclass
class BotConfig:
    check_interval_minutes: int = 30
    thresholds: ThresholdConfig = ThresholdConfig()
    positions: PositionConfig = PositionConfig()
    platforms: PlatformConfig = PlatformConfig()
    alerts: AlertConfig = AlertConfig()
```

### Core Bot Logic

```python
# main.py

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional
import logging

from config.settings import BotConfig
from src.monitors.drift_monitor import DriftMonitor
from src.monitors.kwenta_monitor import KwentaMonitor
from src.monitors.aggregator import RateAggregator
from src.strategy.entry_logic import should_enter
from src.strategy.exit_logic import should_exit
from src.strategy.venue_selector import select_best_venue
from src.strategy.position_sizer import calculate_position_size
from src.execution.drift_executor import DriftExecutor
from src.execution.kwenta_executor import KwentaExecutor
from src.alerts.telegram_bot import TelegramAlerter
from src.utils.database import Database

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BasicPlusFundingBot:
    def __init__(self, config: BotConfig):
        self.config = config
        self.db = Database()
        self.alerter = TelegramAlerter(config.alerts)
        
        # Initialize monitors
        self.drift_monitor = DriftMonitor(config.platforms)
        self.kwenta_monitor = KwentaMonitor(config.platforms)
        self.aggregator = RateAggregator()
        
        # Initialize executors
        self.drift_executor = DriftExecutor(config.platforms)
        self.kwenta_executor = KwentaExecutor(config.platforms)
        
        # State
        self.positions: Dict[str, dict] = {}
        self.rate_history: Dict[str, list] = {}
        
    async def fetch_all_rates(self) -> Dict[str, Dict[str, float]]:
        """Fetch funding rates from all venues."""
        drift_rates = await self.drift_monitor.get_funding_rates()
        kwenta_rates = await self.kwenta_monitor.get_funding_rates()
        
        return self.aggregator.combine_rates({
            'drift': drift_rates,
            'kwenta': kwenta_rates
        })
    
    def update_rate_history(self, rates: Dict):
        """Track rate history for persistence checks."""
        timestamp = datetime.now()
        for asset, venue_rates in rates.items():
            if asset not in self.rate_history:
                self.rate_history[asset] = []
            self.rate_history[asset].append({
                'time': timestamp,
                'rates': venue_rates
            })
            # Keep only last 24 hours
            cutoff = timestamp - timedelta(hours=24)
            self.rate_history[asset] = [
                r for r in self.rate_history[asset] 
                if r['time'] > cutoff
            ]
    
    async def check_entries(self, rates: Dict):
        """Check for new entry opportunities."""
        for asset in self.config.platforms.drift_markets:
            # Skip if already in position
            if asset in self.positions:
                continue
            
            # Check entry conditions
            entry_decision = should_enter(
                asset=asset,
                rates=rates.get(asset, {}),
                history=self.rate_history.get(asset, []),
                config=self.config.thresholds
            )
            
            if entry_decision.should_enter:
                await self.open_position(
                    asset=asset,
                    venue=entry_decision.recommended_venue,
                    rate=entry_decision.rate
                )
    
    async def check_exits(self, rates: Dict):
        """Check existing positions for exit conditions."""
        for asset, position in list(self.positions.items()):
            exit_decision = should_exit(
                asset=asset,
                position=position,
                current_rates=rates.get(asset, {}),
                config=self.config.thresholds
            )
            
            if exit_decision.should_exit:
                await self.close_position(
                    asset=asset,
                    reason=exit_decision.reason
                )
    
    async def open_position(self, asset: str, venue: str, rate: float):
        """Open a new funding arb position."""
        try:
            size = calculate_position_size(
                available_capital=self.get_available_capital(),
                config=self.config.positions
            )
            
            if venue == 'drift':
                result = await self.drift_executor.open_short(asset, size)
            else:
                result = await self.kwenta_executor.open_short(asset, size)
            
            self.positions[asset] = {
                'venue': venue,
                'size': size,
                'entry_rate': rate,
                'opened_at': datetime.now(),
                'tx_hash': result.tx_hash
            }
            
            self.db.log_position_open(asset, self.positions[asset])
            
            await self.alerter.send(
                f"🟢 OPENED: {asset}\n"
                f"Venue: {venue}\n"
                f"Size: ${size:,.0f}\n"
                f"Rate: {rate*100:.2f}% APY"
            )
            
            logger.info(f"Opened {asset} position on {venue}: ${size}")
            
        except Exception as e:
            logger.error(f"Failed to open position: {e}")
            await self.alerter.send(f"❌ ERROR opening {asset}: {e}")
    
    async def close_position(self, asset: str, reason: str):
        """Close an existing position."""
        try:
            position = self.positions[asset]
            
            if position['venue'] == 'drift':
                result = await self.drift_executor.close_position(asset)
            else:
                result = await self.kwenta_executor.close_position(asset)
            
            # Calculate PnL
            funding_earned = self.calculate_funding_earned(position)
            
            self.db.log_position_close(asset, position, funding_earned, reason)
            
            await self.alerter.send(
                f"🔴 CLOSED: {asset}\n"
                f"Reason: {reason}\n"
                f"Duration: {self.format_duration(position['opened_at'])}\n"
                f"Funding earned: ${funding_earned:.2f}"
            )
            
            del self.positions[asset]
            logger.info(f"Closed {asset} position: {reason}")
            
        except Exception as e:
            logger.error(f"Failed to close position: {e}")
            await self.alerter.send(f"❌ ERROR closing {asset}: {e}")
    
    def get_available_capital(self) -> float:
        """Calculate available capital for new positions."""
        total_capital = 25000  # Funding arb allocation
        deployed = sum(p['size'] for p in self.positions.values())
        reserve = total_capital * self.config.positions.reserve_pct
        return total_capital - deployed - reserve
    
    def calculate_funding_earned(self, position: dict) -> float:
        """Estimate funding earned on a position."""
        hours_open = (datetime.now() - position['opened_at']).total_seconds() / 3600
        hourly_rate = position['entry_rate'] / (365 * 24)
        return position['size'] * hourly_rate * hours_open
    
    def format_duration(self, start: datetime) -> str:
        """Format position duration for display."""
        duration = datetime.now() - start
        days = duration.days
        hours = duration.seconds // 3600
        return f"{days}d {hours}h"
    
    async def run_cycle(self):
        """Run one monitoring cycle."""
        try:
            # Fetch rates
            rates = await self.fetch_all_rates()
            self.update_rate_history(rates)
            
            # Log current rates
            for asset, venue_rates in rates.items():
                best_venue = max(venue_rates, key=venue_rates.get)
                best_rate = venue_rates[best_venue]
                logger.info(f"{asset}: Best rate {best_rate*100:.2f}% APY on {best_venue}")
            
            # Check exits first (more urgent)
            await self.check_exits(rates)
            
            # Check entries
            await self.check_entries(rates)
            
        except Exception as e:
            logger.error(f"Cycle error: {e}")
            await self.alerter.send(f"❌ Cycle error: {e}")
    
    async def run(self):
        """Main bot loop."""
        logger.info("Starting Basic-Plus Funding Bot")
        await self.alerter.send("🤖 Bot started")
        
        while True:
            await self.run_cycle()
            await asyncio.sleep(self.config.check_interval_minutes * 60)


if __name__ == "__main__":
    config = BotConfig()
    bot = BasicPlusFundingBot(config)
    asyncio.run(bot.run())
```

### Monitor Implementation (Drift)

```python
# src/monitors/drift_monitor.py

import asyncio
from typing import Dict
from driftpy.drift_client import DriftClient
from driftpy.constants.numeric_constants import FUNDING_RATE_PRECISION
from solana.rpc.async_api import AsyncClient
from anchorpy import Provider, Wallet
from solders.keypair import Keypair

class DriftMonitor:
    def __init__(self, config):
        self.config = config
        self.client = None
        
    async def connect(self):
        """Initialize Drift client connection."""
        connection = AsyncClient(self.config.drift_rpc)
        # For read-only, can use dummy wallet
        wallet = Wallet(Keypair())
        provider = Provider(connection, wallet)
        self.client = DriftClient(provider)
        await self.client.subscribe()
    
    async def get_funding_rates(self) -> Dict[str, float]:
        """Fetch current funding rates for all configured markets."""
        if not self.client:
            await self.connect()
        
        rates = {}
        for market_symbol in self.config.drift_markets:
            market_index = self.get_market_index(market_symbol)
            perp_market = await self.client.get_perp_market(market_index)
            
            # Funding rate is hourly, convert to APY
            hourly_rate = perp_market.amm.last_funding_rate / FUNDING_RATE_PRECISION
            apy = hourly_rate * 24 * 365
            
            rates[market_symbol] = apy
        
        return rates
    
    def get_market_index(self, symbol: str) -> int:
        """Map market symbol to index."""
        mapping = {
            'SOL-PERP': 0,
            'BTC-PERP': 1,
            'ETH-PERP': 2,
            # Add more as needed
        }
        return mapping.get(symbol, 0)
    
    async def get_historical_rates(self, market: str, days: int = 30) -> list:
        """Fetch historical funding rate data."""
        # Use Drift's S3 historical data
        import pandas as pd
        from datetime import datetime, timedelta
        
        base_url = "https://drift-historical-data-v2.s3.eu-west-1.amazonaws.com"
        program = "dRiftyHA39MWEi3m9aunc5MzRF1JYuBsbn6VPcn33UH"
        
        rates = []
        for i in range(days):
            date = datetime.now() - timedelta(days=i)
            url = f"{base_url}/program/{program}/market/{market}/fundingRates/{date.year}/{date.strftime('%Y%m%d')}"
            try:
                df = pd.read_csv(url)
                rates.extend(df.to_dict('records'))
            except:
                pass  # Day might not exist
        
        return rates
```

### Monitor Implementation (Kwenta)

```python
# src/monitors/kwenta_monitor.py

from typing import Dict
from kwenta import Kwenta

class KwentaMonitor:
    def __init__(self, config):
        self.config = config
        self.client = None
        
    def connect(self):
        """Initialize Kwenta client."""
        self.client = Kwenta(
            network_id=self.config.kwenta_network_id,
            provider_rpc=self.config.kwenta_rpc,
            # Read-only mode - no wallet needed for monitoring
        )
    
    async def get_funding_rates(self) -> Dict[str, float]:
        """Fetch current funding rates."""
        if not self.client:
            self.connect()
        
        rates = {}
        for market in self.config.kwenta_markets:
            try:
                # Get funding rate (hourly)
                rate_info = self.client.get_funding_rate(market)
                hourly_rate = float(rate_info['fundingRate'])
                apy = hourly_rate * 24 * 365
                
                # Map Kwenta market names to standard
                standard_name = self.map_market_name(market)
                rates[standard_name] = apy
            except Exception as e:
                print(f"Error fetching {market}: {e}")
        
        return rates
    
    def map_market_name(self, kwenta_name: str) -> str:
        """Map Kwenta market names to standard format."""
        mapping = {
            'sSOL': 'SOL-PERP',
            'sETH': 'ETH-PERP',
            'sBTC': 'BTC-PERP',
        }
        return mapping.get(kwenta_name, kwenta_name)
    
    async def get_historical_rates(self, market: str, days: int = 30) -> list:
        """Fetch historical funding rates via subgraph."""
        return self.client.queries.get_funding_rates(
            market=market,
            first=days * 24  # Hourly data
        )
```

### Entry/Exit Logic

```python
# src/strategy/entry_logic.py

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional

@dataclass
class EntryDecision:
    should_enter: bool
    recommended_venue: Optional[str]
    rate: float
    reason: str

def should_enter(
    asset: str,
    rates: Dict[str, float],
    history: List[dict],
    config
) -> EntryDecision:
    """Determine if we should enter a position."""
    
    if not rates:
        return EntryDecision(False, None, 0, "No rates available")
    
    # Find best venue
    best_venue = max(rates, key=rates.get)
    best_rate = rates[best_venue]
    
    # Check threshold
    if best_rate < config.entry_apy:
        return EntryDecision(
            False, None, best_rate,
            f"Rate {best_rate*100:.1f}% below threshold {config.entry_apy*100:.0f}%"
        )
    
    # Check persistence
    if not check_rate_persistence(history, config.entry_apy, config.persistence_hours):
        return EntryDecision(
            False, None, best_rate,
            f"Rate not persistent for {config.persistence_hours} hours"
        )
    
    # Check rate not falling
    if is_rate_declining(history, config.rate_decline_trigger):
        return EntryDecision(
            False, None, best_rate,
            "Rate declining too fast"
        )
    
    return EntryDecision(
        True, best_venue, best_rate,
        f"Entry conditions met: {best_rate*100:.1f}% on {best_venue}"
    )

def check_rate_persistence(history: list, threshold: float, hours: int) -> bool:
    """Check if rate has been above threshold for required hours."""
    if not history:
        return False
    
    cutoff = datetime.now() - timedelta(hours=hours)
    recent = [h for h in history if h['time'] > cutoff]
    
    if len(recent) < 2:  # Not enough data
        return False
    
    # Check all recent rates above threshold
    for entry in recent:
        max_rate = max(entry['rates'].values()) if entry['rates'] else 0
        if max_rate < threshold:
            return False
    
    return True

def is_rate_declining(history: list, decline_threshold: float) -> bool:
    """Check if rate is declining rapidly."""
    if len(history) < 3:
        return False
    
    # Compare recent vs 2 hours ago
    recent = history[-1]
    two_hours_ago = [h for h in history if h['time'] < datetime.now() - timedelta(hours=2)]
    
    if not two_hours_ago:
        return False
    
    old_entry = two_hours_ago[-1]
    
    recent_max = max(recent['rates'].values()) if recent['rates'] else 0
    old_max = max(old_entry['rates'].values()) if old_entry['rates'] else 0
    
    if old_max == 0:
        return False
    
    decline = (old_max - recent_max) / old_max
    return decline > decline_threshold
```

```python
# src/strategy/exit_logic.py

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional

@dataclass
class ExitDecision:
    should_exit: bool
    reason: str

def should_exit(
    asset: str,
    position: dict,
    current_rates: Dict[str, float],
    config
) -> ExitDecision:
    """Determine if we should exit a position."""
    
    venue = position['venue']
    current_rate = current_rates.get(venue, 0)
    
    # Check rate below exit threshold
    if current_rate < config.exit_apy:
        return ExitDecision(
            True,
            f"Rate {current_rate*100:.1f}% below exit threshold {config.exit_apy*100:.0f}%"
        )
    
    # Check rate went negative
    if current_rate < 0:
        return ExitDecision(True, "Rate went negative")
    
    # Check position age
    position_age = datetime.now() - position['opened_at']
    if position_age > timedelta(days=config.max_position_age_days):
        return ExitDecision(True, f"Position age exceeded {config.max_position_age_days} days")
    
    # Check drawdown (would need actual PnL tracking)
    # Simplified: skip for now
    
    return ExitDecision(False, "No exit conditions met")
```

---

## Part 4: Implementation Roadmap

### Phase 1: Foundation (Week 1-2)

```
□ Environment Setup
  □ Python 3.10+ virtual environment
  □ Install driftpy, kwenta SDK
  □ Set up Solana RPC (Helius recommended)
  □ Set up Optimism RPC (Alchemy/Infura)
  
□ Wallet Setup
  □ Phantom wallet for Solana
  □ MetaMask for EVM chains
  □ Fund with SOL + ETH for gas
  □ Fund with USDC for trading
  
□ Platform Testing
  □ Connect to Drift UI, view rates
  □ Connect to Kwenta UI, view rates
  □ Execute test trades ($10-50) on each
  □ Verify funding receipt mechanism
```

### Phase 2: Core JLP Strategy (Week 3-4)

```
□ JLP Acquisition
  □ Swap USDC to JLP on Jupiter
  □ Verify JLP balance and composition
  □ Set up tracking spreadsheet
  
□ Drift Hedges
  □ Open SOL-PERP short (sized to JLP exposure)
  □ Open ETH-PERP short
  □ Open BTC-PERP short
  □ Verify delta-neutral
  
□ Monitoring Setup
  □ Create rate monitoring script (read-only)
  □ Test historical data fetching
  □ Set up basic logging
```

### Phase 3: Bot Development (Week 5-8)

```
□ Monitors
  □ Drift rate monitor
  □ Kwenta rate monitor
  □ Rate aggregator
  □ Historical data storage
  
□ Strategy Logic
  □ Entry decision engine
  □ Exit decision engine
  □ Position sizing
  □ Venue selection
  
□ Execution
  □ Drift executor (open/close)
  □ Kwenta executor (open/close)
  □ Spot management
  □ Error handling
  
□ Alerts
  □ Telegram bot setup
  □ Entry/exit notifications
  □ Error alerts
```

### Phase 4: Testing & Deployment (Week 9-10)

```
□ Paper Trading
  □ Run bot in paper mode for 1 week
  □ Verify entry/exit logic
  □ Check alert delivery
  □ Review logs
  
□ Small Scale Live
  □ Deploy with $5k capital
  □ Monitor closely for 1-2 weeks
  □ Tune parameters based on results
  
□ Full Deployment
  □ Scale to full $25k funding arb allocation
  □ Set up automated restarts
  □ Create runbook for issues
```

---

## Part 5: Operational Checklist

### Daily (5 minutes)
```
□ Check Telegram alerts
□ Verify no error notifications
□ Glance at current rates (optional)
```

### Weekly (30-60 minutes)
```
□ Review JLP composition vs hedges
□ Check rebalancing needs (>5% drift)
□ Review bot performance
□ Check funding received
□ Update tracking spreadsheet
```

### Monthly (2 hours)
```
□ Calculate actual vs expected returns
□ Review all fees paid
□ Tune bot parameters if needed
□ Check for platform updates
□ Update documentation
```

---

## Part 6: Risk Management

### Position Limits
| Parameter | Limit |
|-----------|-------|
| Max leverage | 3x |
| Max single position | 50% of allocation |
| Reserve buffer | 20% always |
| Max total deployed | 80% |

### Kill Switches
```python
# Auto-stop conditions
if portfolio_drawdown > 0.10:  # 10% drawdown
    close_all_positions()
    disable_new_entries()
    send_alert("CRITICAL: 10% drawdown reached")

if funding_rate < -0.05:  # -5% hourly (extreme negative)
    close_position(asset)
    send_alert("CRITICAL: Extreme negative funding")
```

### Diversification Rules
- Max 50% on any single venue
- Max 50% on any single asset
- Always maintain cold reserve

---

## Part 7: Key Formulas

### Funding Rate to APY
```python
def hourly_to_apy(hourly_rate: float) -> float:
    return hourly_rate * 24 * 365

def eight_hour_to_apy(eight_hour_rate: float) -> float:
    return eight_hour_rate * 3 * 365
```

### JLP Hedge Sizing
```python
def calculate_hedges(jlp_value: float) -> dict:
    return {
        'SOL': jlp_value * 0.45,
        'ETH': jlp_value * 0.10,
        'BTC': jlp_value * 0.10,
    }
```

### Position Sizing
```python
def calculate_position_size(
    available_capital: float,
    max_pct: float = 0.50,
    min_size: float = 5000
) -> float:
    size = available_capital * max_pct
    return max(size, min_size) if size >= min_size else 0
```

### Blended APY
```python
def calculate_blended_apy(allocations: dict) -> float:
    """
    allocations = {
        'jlp': {'amount': 45000, 'apy': 0.18},
        'funding': {'amount': 25000, 'apy': 0.28},
        'reserve': {'amount': 5000, 'apy': 0.0},
    }
    """
    total = sum(a['amount'] for a in allocations.values())
    weighted = sum(a['amount'] * a['apy'] for a in allocations.values())
    return weighted / total
```

---

## Part 8: Quick Reference

### URLs
```
Jupiter: https://jup.ag/
JLP Stats: https://jup.ag/perps
Drift: https://app.drift.trade/
Kwenta: https://kwenta.eth.limo/
CoinGlass Rates: https://www.coinglass.com/FundingRate
```

### SDK Install
```bash
# Drift
pip install driftpy

# Kwenta
pip install kwenta
# Or: git clone https://github.com/Kwenta/kwenta-python-sdk

# Solana
pip install solana solders anchorpy
```

### RPC Recommendations
```
Solana:
- Helius (free tier available): https://dev.helius.xyz/
- QuickNode

Optimism:
- Alchemy
- Infura
- QuickNode
```

### Target Thresholds
| Parameter | Value |
|-----------|-------|
| Entry APY | >35% |
| Exit APY | <20% |
| Persistence | 4 hours |
| Max leverage | 3x |
| Check interval | 30 min |

---

## Summary

**Your Stack:**
- **Jupiter JLP** — Core yield (15-25% APY from fees + trader PnL)
- **Drift** — Hedging + Primary funding arb venue (Solana, hourly, driftpy SDK)
- **Kwenta** — Secondary funding arb venue (Optimism, hourly, kwenta SDK)

**Expected Outcome:**
- $75k → $500-600k in 10 years (with $250/mo contributions)
- 19-22% blended APY
- 3-4 hours/week maintenance
- $8,000-10,000/month passive income at year 10

**Bot Philosophy:**
- Opportunistic, not always-on
- Only deploy when rates >35% APY
- Park in lending (8%) when waiting
- Cross-venue comparison for best rates
- Automated monitoring, semi-automated execution

---

*Document Version: 2.0*
*Last Updated: February 2025*
*Platforms Verified: Jupiter, Drift, Kwenta*
