#!/usr/bin/env python3
"""
Portfolio Report Generator

Purpose:
    Generates a point-in-time portfolio report showing positions,
    allocations, hedge status, cumulative funding earned, and
    performance vs plan targets.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - pyyaml
    - ccxt

Usage:
    python scripts/portfolio_report.py
    python scripts/portfolio_report.py --output data/logs/report_20260203.txt

Notes:
    - Can be run manually or scheduled via cron
    - Reads live positions from exchanges
    - Compares against plan targets from master plan
"""

# Standard library imports
import asyncio
import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Local imports
from src.bot import load_config
from src.exchanges.coinbase import CoinbaseClient
from src.exchanges.hyperliquid import HyperliquidClient
from src.portfolio.positions import PositionTracker
from src.strategy.funding import FundingMonitor
from src.portfolio.risk import RiskManager
from src.monitoring.dashboard import Dashboard

logger = logging.getLogger(__name__)

DEFAULT_CONFIG = Path("config/settings.yaml")


async def generate_report(config: dict) -> str:
    """Generate a formatted portfolio report.

    Args:
        config: Parsed config dictionary.

    Returns:
        Report as formatted string.
    """
    # Initialize exchanges
    cb_config = config["exchanges"]["coinbase"]
    coinbase = CoinbaseClient(
        api_key=cb_config.get("api_key", ""),
        api_secret=cb_config.get("api_secret", ""),
        sandbox=cb_config.get("sandbox", True),
        dry_run=True,
    )

    hl_config = config["exchanges"]["hyperliquid"]
    hyperliquid = HyperliquidClient(
        wallet_address=hl_config.get("wallet_address", ""),
        private_key=hl_config.get("api_secret", ""),
        testnet=hl_config.get("testnet", True),
        dry_run=True,
    )

    # Connect (gracefully handle failures)
    try:
        await coinbase.connect()
    except Exception as e:
        logger.warning("Coinbase connection failed: %s", e)
        coinbase = None

    try:
        await hyperliquid.connect()
    except Exception as e:
        logger.warning("Hyperliquid connection failed: %s", e)
        hyperliquid = None

    # Build report components
    position_tracker = PositionTracker(config, coinbase=coinbase, hyperliquid=hyperliquid)
    funding_monitor = FundingMonitor(config, hyperliquid=hyperliquid)
    risk_manager = RiskManager(config, hyperliquid=hyperliquid, position_tracker=position_tracker)
    dashboard = Dashboard(
        config,
        position_tracker=position_tracker,
        funding_monitor=funding_monitor,
        risk_manager=risk_manager,
    )

    # Refresh positions
    await position_tracker.refresh()

    # Poll funding rates once
    if hyperliquid:
        await funding_monitor._poll_all()

    # Generate report
    report = await dashboard.generate_report()

    # Cleanup
    if coinbase:
        await coinbase.disconnect()
    if hyperliquid:
        await hyperliquid.disconnect()

    return report


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Generate portfolio report")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output file path (prints to stdout if omitted)",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="Path to settings.yaml",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    report = asyncio.run(generate_report(config))

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report)
        print(f"Report saved to {args.output}")
    else:
        print(report)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    main()
