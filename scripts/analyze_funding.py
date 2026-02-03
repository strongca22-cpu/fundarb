#!/usr/bin/env python3
"""
Funding Rate Analysis

Purpose:
    Analyzes historical funding rate data to evaluate assets for
    inclusion in the portfolio. Computes statistics like average
    rate, % positive periods, negative streaks, and estimated
    monthly yield at various position sizes.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - csv (standard library)

Usage:
    python scripts/analyze_funding.py --symbol BTC
    python scripts/analyze_funding.py --symbol SOL --compare BTC ETH

Notes:
    - Reads from data/funding_rates/{symbol}_funding.csv
    - Helps with Tier 4 asset evaluation (decision framework from master plan)
    - Criteria: 30-day avg positive, manageable negative periods

Data Sources:
    - data/funding_rates/ (populated by fetch_funding_rates.py)
"""

# Standard library imports
import csv
import argparse
import logging
from decimal import Decimal
from pathlib import Path

# Constants
DATA_DIR = Path("data/funding_rates")
PERIODS_PER_DAY = 3  # Funding every 8 hours

logger = logging.getLogger(__name__)


def _load_rates(symbol: str) -> list[dict]:
    """Load funding rate data from CSV.

    Args:
        symbol: Asset symbol.

    Returns:
        List of dicts with keys: timestamp, datetime, symbol, funding_rate
    """
    filepath = DATA_DIR / f"{symbol}_funding.csv"
    if not filepath.exists():
        logger.error("No data file found: %s", filepath)
        logger.error("Run: python scripts/fetch_funding_rates.py --symbols %s", symbol)
        return []

    records = []
    with open(filepath, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["funding_rate"] = Decimal(row["funding_rate"])
            records.append(row)
    return records


def analyze_asset(symbol: str) -> dict:
    """Run funding rate analysis for a single asset.

    Computes:
        - Average rate (8hr, daily, annualized)
        - % of periods with positive funding
        - Longest negative streak
        - Estimated monthly yield at $10k, $25k, $50k notional

    Args:
        symbol: Asset symbol.

    Returns:
        Dict of computed statistics.
    """
    records = _load_rates(symbol)
    if not records:
        return {"symbol": symbol, "error": "No data"}

    rates = [r["funding_rate"] for r in records]
    n = len(rates)

    # Basic stats
    avg_rate = sum(rates) / n
    avg_daily = avg_rate * PERIODS_PER_DAY
    avg_annual = avg_daily * 365

    positive_count = sum(1 for r in rates if r > 0)
    pct_positive = Decimal(str(positive_count)) / n * 100

    # Negative streaks
    max_neg_streak = 0
    current_streak = 0
    for r in rates:
        if r < 0:
            current_streak += 1
            max_neg_streak = max(max_neg_streak, current_streak)
        else:
            current_streak = 0

    # Monthly yield estimates (30 days * 3 periods/day = 90 periods)
    monthly_periods = 90
    monthly_rate = avg_rate * monthly_periods

    stats = {
        "symbol": symbol,
        "total_periods": n,
        "days_covered": n / PERIODS_PER_DAY,
        "avg_rate_8hr": f"{avg_rate:.6f}",
        "avg_rate_8hr_pct": f"{avg_rate * 100:.4f}%",
        "avg_daily_rate": f"{avg_daily:.6f}",
        "annualized_rate": f"{avg_annual * 100:.2f}%",
        "pct_positive": f"{pct_positive:.1f}%",
        "max_negative_streak": max_neg_streak,
        "max_negative_streak_hours": max_neg_streak * 8,
        "monthly_yield_10k": f"${monthly_rate * 10000:.2f}",
        "monthly_yield_25k": f"${monthly_rate * 25000:.2f}",
        "monthly_yield_50k": f"${monthly_rate * 50000:.2f}",
    }

    return stats


def compare_assets(symbols: list[str]) -> None:
    """Compare funding profiles across multiple assets.

    Args:
        symbols: List of asset symbols to compare.
    """
    print(f"\n{'='*70}")
    print(f"  FUNDING RATE COMPARISON")
    print(f"{'='*70}")
    print(f"\n  {'Metric':<25}", end="")
    for sym in symbols:
        print(f"{sym:>15}", end="")
    print()
    print(f"  {'-'*25}", end="")
    for _ in symbols:
        print(f"{'-'*15}", end="")
    print()

    all_stats = {sym: analyze_asset(sym) for sym in symbols}

    metrics = [
        ("Days covered", "days_covered"),
        ("Avg rate (8hr)", "avg_rate_8hr_pct"),
        ("Annualized", "annualized_rate"),
        ("% Positive", "pct_positive"),
        ("Max neg streak (hrs)", "max_negative_streak_hours"),
        ("Monthly @ $10k", "monthly_yield_10k"),
        ("Monthly @ $25k", "monthly_yield_25k"),
        ("Monthly @ $50k", "monthly_yield_50k"),
    ]

    for label, key in metrics:
        print(f"  {label:<25}", end="")
        for sym in symbols:
            val = all_stats[sym].get(key, "N/A")
            print(f"{str(val):>15}", end="")
        print()

    print(f"\n{'='*70}")


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Analyze historical funding rate data"
    )
    parser.add_argument("--symbol", required=True, help="Primary asset to analyze")
    parser.add_argument(
        "--compare",
        nargs="*",
        default=[],
        help="Additional assets to compare against",
    )
    args = parser.parse_args()

    stats = analyze_asset(args.symbol)

    if "error" in stats:
        print(f"Error: {stats['error']}")
        return

    print(f"\n{'='*50}")
    print(f"  {args.symbol} FUNDING RATE ANALYSIS")
    print(f"{'='*50}")
    for key, value in stats.items():
        if key == "symbol":
            continue
        label = key.replace("_", " ").title()
        print(f"  {label:<30} {value}")
    print(f"{'='*50}")

    if args.compare:
        compare_assets([args.symbol] + args.compare)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
