# Next Steps — Funding Rate Arbitrage Bot

**Last Updated:** 2026-02-03

---

## Immediate (Do Before First Run)

### 1. Set Up Exchange Credentials
Create a `.env` file at project root with your API keys:
```bash
# Coinbase Advanced Trade API
COINBASE_API_KEY=your_key_here
COINBASE_API_SECRET=your_secret_here

# Hyperliquid
HYPERLIQUID_API_KEY=your_wallet_address
HYPERLIQUID_API_SECRET=your_private_key
HYPERLIQUID_WALLET=your_wallet_address

# Optional: Alerts
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

Load them before running: `source .env && export $(cut -d= -f1 .env)`

Or use `python-dotenv` integration (add to `bot.py` `load_config()`).

### 2. Test Connectivity (No Credentials Needed)
```bash
# Fetch live BTC funding rate (public API, no auth needed)
python3 -c "
import asyncio, ccxt.async_support as ccxt
async def test():
    hl = ccxt.hyperliquid({'enableRateLimit': True})
    await hl.load_markets()
    rate = await hl.fetch_funding_rate('BTC/USDC:USDC')
    print(f'BTC funding rate: {rate[\"fundingRate\"]}')
    await hl.close()
asyncio.run(test())
"
```

### 3. Fetch Historical Funding Data
```bash
# Download 90 days of BTC funding rates
python scripts/fetch_funding_rates.py --symbols BTC --days 90

# Analyze the data
python scripts/analyze_funding.py --symbol BTC
```

---

## Short-Term (Week 1)

### 4. Run Bot in Monitor Mode
```bash
# Start in tmux for persistence
tmux new -s fundarb
python -m src.bot --config config/settings.yaml --log-level INFO 2>&1 | tee data/logs/bot_$(date +%Y%m%d).log
```
- Bot will connect (or gracefully skip if no credentials)
- Monitor funding rates every 5 minutes
- Print status report every 5 cycles
- Save snapshots every 5 minutes
- Press Ctrl+C for clean shutdown

### 5. Add dotenv Support
Add automatic `.env` loading to `bot.py` so credentials load without manual export:
```python
from dotenv import load_dotenv
load_dotenv()
```

### 6. Validate Against Live Data
- Verify funding rates match what you see on Hyperliquid UI
- Verify Coinbase balances match your account
- Check that position tracking is accurate
- Run `scripts/portfolio_report.py` and compare to manual calculations

---

## Medium-Term (Weeks 2-4)

### 7. Enable Exchange Authentication
- Set up Coinbase API keys (read-only first, then trade permissions)
- Set up Hyperliquid wallet (testnet first, then mainnet)
- Switch `sandbox: false` and `testnet: false` in config once validated

### 8. Test on Hyperliquid Testnet
- Get testnet USDC from Hyperliquid faucet
- Open a small testnet short position
- Verify position tracking picks it up
- Verify funding payment tracking works

### 9. Write Unit Tests
Priority test files:
- `tests/test_exchanges.py` — Mock CCXT calls, verify our wrappers
- `tests/test_strategy.py` — Test funding entry/exit logic, hedge calculations
- `tests/test_portfolio.py` — Test allocation math, risk checks, snapshot serialization

### 10. Fetch Multi-Asset Data
```bash
python scripts/fetch_funding_rates.py --symbols BTC ETH SOL --days 90
python scripts/analyze_funding.py --symbol BTC --compare ETH SOL
```
This will inform the Phase 2 (ETH) and Phase 3 (SOL) deployment decisions.

---

## Before Going Live

### 11. Remove Dry-Run Flag
In `src/bot.py`, change `dry_run=True` to `dry_run=False` for both exchanges.
**Only do this after:**
- [ ] Testnet validation complete
- [ ] Position tracking verified accurate
- [ ] Funding rate signals match expectations
- [ ] Risk limits tested and working
- [ ] Alert channels configured and tested

### 12. Deploy Small ($3k) Initial Position
Per the master plan Phase 1:
- Fund Hyperliquid with $3,000 USDC
- Open $3,000 BTC short (the bot will handle this once dry_run=False)
- Monitor closely for first 48 hours

### 13. Set Up Persistent Monitoring
- Configure Discord/Telegram alerts
- Set up cron for daily report: `0 9 * * * python scripts/portfolio_report.py --output data/logs/daily_$(date +\%Y\%m\%d).txt`
- Monitor VPS disk space (per CLAUDE.md rules)

---

## File Reference

| File | Purpose | Status |
|------|---------|--------|
| `src/bot.py` | Main bot entry point | Implemented |
| `src/exchanges/coinbase.py` | Coinbase via CCXT | Implemented |
| `src/exchanges/hyperliquid.py` | Hyperliquid via CCXT | Implemented |
| `src/strategy/funding.py` | Funding rate monitor | Implemented |
| `src/strategy/hedge.py` | 70/30 hedge manager | Implemented |
| `src/strategy/rebalance.py` | Portfolio rebalancer | Implemented |
| `src/portfolio/positions.py` | Position aggregation | Implemented |
| `src/portfolio/allocation.py` | Allocation tracking | Implemented |
| `src/portfolio/risk.py` | Risk management | Implemented |
| `src/monitoring/alerts.py` | Alert dispatcher | Implemented |
| `src/monitoring/dashboard.py` | CLI dashboard | Implemented |
| `scripts/fetch_funding_rates.py` | Historical data fetcher | Implemented |
| `scripts/analyze_funding.py` | Funding analysis | Implemented |
| `scripts/portfolio_report.py` | Report generator | Implemented |
| `config/settings.yaml` | Configuration | Complete |
| `tests/test_*.py` | Unit tests | Empty (TODO) |
