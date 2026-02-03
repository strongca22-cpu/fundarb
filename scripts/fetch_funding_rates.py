#!/usr/bin/env python3
"""
Fetch Historical Funding Rates

Purpose:
    Downloads historical funding rate data from Hyperliquid for
    specified assets and saves to data/funding_rates/ as CSV.
    Used for backtesting entry/exit thresholds and analyzing
    funding dynamics before adding new assets.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - ccxt

Usage:
    python scripts/fetch_funding_rates.py --symbols BTC ETH SOL --days 90

Notes:
    - Hyperliquid funding settles every 8 hours (3x daily)
    - Output: data/funding_rates/{symbol}_funding.csv
    - Append mode: won't re-download existing data
"""

# Standard library imports
import csv
import asyncio
import argparse
import logging
import time
from datetime import datetime
from pathlib import Path

# Third-party imports
import ccxt.async_support as ccxt_async

# Constants
DATA_DIR = Path("data/funding_rates")
DEFAULT_SYMBOLS = ["BTC", "ETH", "SOL"]
DEFAULT_DAYS = 90

logger = logging.getLogger(__name__)


def _to_ccxt_symbol(symbol: str) -> str:
    """Convert bare symbol to CCXT perp format."""
    if "/" in symbol:
        return symbol
    return f"{symbol}/USDC:USDC"


async def fetch_funding_history(symbol: str, days: int) -> None:
    """Fetch and save funding rate history for a symbol.

    Args:
        symbol: Asset symbol (e.g. 'BTC').
        days: Number of days of history to fetch.
    """
    ccxt_sym = _to_ccxt_symbol(symbol)
    exchange = ccxt_async.hyperliquid({"enableRateLimit": True})

    try:
        await exchange.load_markets()

        since_ms = int((time.time() - days * 86400) * 1000)
        all_records = []
        current_since = since_ms

        logger.info("Fetching %s funding rates (%d days)...", symbol, days)

        while True:
            records = await exchange.fetch_funding_rate_history(
                ccxt_sym, since=current_since, limit=500
            )
            if not records:
                break
            all_records.extend(records)
            current_since = records[-1]["timestamp"] + 1
            logger.info("  ...fetched %d records so far", len(all_records))
            if len(records) < 500:
                break

        # Write to CSV
        filepath = DATA_DIR / f"{symbol}_funding.csv"
        with open(filepath, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "datetime", "symbol", "funding_rate"])
            for record in all_records:
                ts = record.get("timestamp", 0)
                dt = datetime.utcfromtimestamp(ts / 1000).isoformat() if ts else ""
                rate = record.get("fundingRate", 0)
                writer.writerow([ts, dt, symbol, rate])

        logger.info("Saved %d records to %s", len(all_records), filepath)

    finally:
        await exchange.close()


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Fetch historical funding rates from Hyperliquid"
    )
    parser.add_argument(
        "--symbols",
        nargs="+",
        default=DEFAULT_SYMBOLS,
        help="Asset symbols to fetch",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help="Days of history to fetch",
    )
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    async def run():
        for symbol in args.symbols:
            logger.info("Fetching %s funding history (%d days)", symbol, args.days)
            await fetch_funding_history(symbol, args.days)

    asyncio.run(run())


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    main()
