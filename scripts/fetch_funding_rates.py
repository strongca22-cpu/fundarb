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
    - requests
    - pandas

Usage:
    python scripts/fetch_funding_rates.py --symbols BTC ETH SOL --days 90

Notes:
    - Hyperliquid funding settles every 8 hours (3x daily)
    - Output: data/funding_rates/{symbol}_funding.csv
    - Append mode: won't re-download existing data
"""

# Standard library imports
import argparse
import logging
from pathlib import Path

# Constants
DATA_DIR = Path("data/funding_rates")
DEFAULT_SYMBOLS = ["BTC", "ETH", "SOL"]
DEFAULT_DAYS = 90

logger = logging.getLogger(__name__)


def fetch_funding_history(symbol: str, days: int) -> None:
    """Fetch and save funding rate history for a symbol.

    Args:
        symbol: Asset symbol (e.g. 'BTC').
        days: Number of days of history to fetch.
    """
    raise NotImplementedError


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
    for symbol in args.symbols:
        logger.info(f"Fetching {symbol} funding history ({args.days} days)")
        fetch_funding_history(symbol, args.days)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
