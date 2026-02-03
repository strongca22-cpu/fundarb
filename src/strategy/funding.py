#!/usr/bin/env python3
"""
Funding Rate Monitor

Purpose:
    Continuously monitors funding rates across tracked assets.
    Determines when to enter/exit hedged positions based on
    configurable thresholds (min entry rate, sustained negative exit trigger).

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - asyncio

Notes:
    - Funding rates are per-8hr on Hyperliquid
    - Thresholds differ by asset (SOL tighter than BTC/ETH)
    - See config/settings.yaml funding section

Data Sources:
    - Live rates: Hyperliquid API via CCXT
    - Historical: data/funding_rates/
"""

# Standard library imports
import csv
import asyncio
import logging
from decimal import Decimal
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Hyperliquid settles funding every 8 hours
FUNDING_INTERVAL_HOURS = 8
PERIODS_PER_DAY = 3
PERIODS_PER_WEEK = 21  # 3 per day * 7 days


@dataclass
class FundingSnapshot:
    """A point-in-time funding rate observation."""
    symbol: str
    rate: Decimal               # Per-8hr rate (e.g. 0.0001 = 0.01%)
    timestamp: datetime
    annualized: Optional[Decimal] = None


@dataclass
class FundingState:
    """Tracks rolling funding state for an asset."""
    symbol: str
    current_rate: Decimal = Decimal("0")
    avg_rate_24h: Decimal = Decimal("0")
    avg_rate_7d: Decimal = Decimal("0")
    negative_since: Optional[datetime] = None
    history: list[FundingSnapshot] = field(default_factory=list)


class FundingMonitor:
    """Monitors funding rates and signals entry/exit decisions.

    Responsibilities:
        - Poll funding rates at configured interval
        - Maintain rolling averages (24h, 7d)
        - Track sustained negative periods
        - Signal when entry/exit thresholds are hit
        - Persist funding history to data/funding_rates/
    """

    def __init__(self, config: dict, hyperliquid=None):
        """Initialize the funding monitor.

        Args:
            config: Parsed settings.yaml config dict.
            hyperliquid: HyperliquidClient instance.
        """
        self.config = config
        self.hyperliquid = hyperliquid
        self.states: dict[str, FundingState] = {}
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # Config
        funding_config = config.get("funding", {})
        self.poll_interval = funding_config.get("poll_interval_seconds", 300)
        self.min_entry = {
            k: Decimal(str(v))
            for k, v in funding_config.get("min_entry", {}).items()
        }
        self.exit_triggers = funding_config.get("exit_trigger", {})

        # Data persistence
        self._data_dir = Path(config.get("data", {}).get("funding_rates_dir", "data/funding_rates"))
        self._data_dir.mkdir(parents=True, exist_ok=True)

        # Initialize states for tracked symbols
        allocations = config.get("portfolio", {}).get("allocations", {})
        for symbol in allocations:
            self.states[symbol] = FundingState(symbol=symbol)

    async def start(self) -> None:
        """Start the funding rate polling loop."""
        self._running = True
        self._task = asyncio.create_task(self._poll_loop())
        logger.info("Funding monitor started (interval=%ds)", self.poll_interval)

    async def stop(self) -> None:
        """Stop the polling loop gracefully."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Funding monitor stopped")

    async def _poll_loop(self) -> None:
        """Internal polling loop that fetches rates on schedule."""
        while self._running:
            try:
                await self._poll_all()
            except Exception as e:
                logger.error("Funding poll error: %s", e)
            await asyncio.sleep(self.poll_interval)

    async def _poll_all(self) -> None:
        """Poll funding rates for all tracked symbols."""
        if not self.hyperliquid:
            logger.warning("No Hyperliquid client configured, skipping poll")
            return

        now = datetime.utcnow()
        for symbol, state in self.states.items():
            try:
                rate = await self.hyperliquid.get_funding_rate(symbol)
                annualized = rate * PERIODS_PER_DAY * 365

                snapshot = FundingSnapshot(
                    symbol=symbol,
                    rate=rate,
                    timestamp=now,
                    annualized=annualized,
                )

                state.current_rate = rate
                state.history.append(snapshot)

                # Trim history to 7 days of data (max ~21 * 7 = 147 periods)
                cutoff = now - timedelta(days=7)
                state.history = [s for s in state.history if s.timestamp >= cutoff]

                # Compute rolling averages
                state.avg_rate_24h = self._compute_avg(state.history, hours=24)
                state.avg_rate_7d = self._compute_avg(state.history, hours=168)

                # Track sustained negative periods
                if rate < 0:
                    if state.negative_since is None:
                        state.negative_since = now
                else:
                    state.negative_since = None

                # Persist to CSV
                self._append_to_csv(snapshot)

                logger.debug(
                    "%s funding: %s (24h avg: %s, 7d avg: %s, ann: %s%%)",
                    symbol, rate, state.avg_rate_24h, state.avg_rate_7d,
                    annualized * 100,
                )

            except Exception as e:
                logger.error("Failed to poll %s funding: %s", symbol, e)

    def _compute_avg(self, history: list[FundingSnapshot], hours: int) -> Decimal:
        """Compute average funding rate over a time window.

        Args:
            history: List of FundingSnapshot records.
            hours: Number of hours to look back.

        Returns:
            Average rate as Decimal, or 0 if no data.
        """
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        recent = [s for s in history if s.timestamp >= cutoff]
        if not recent:
            return Decimal("0")
        return sum(s.rate for s in recent) / len(recent)

    def _append_to_csv(self, snapshot: FundingSnapshot) -> None:
        """Append a funding snapshot to the asset's CSV file.

        Args:
            snapshot: The FundingSnapshot to persist.
        """
        filepath = self._data_dir / f"{snapshot.symbol}_funding.csv"
        file_exists = filepath.exists()

        with open(filepath, "a", newline="") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["timestamp", "symbol", "rate", "annualized"])
            writer.writerow([
                snapshot.timestamp.isoformat(),
                snapshot.symbol,
                str(snapshot.rate),
                str(snapshot.annualized) if snapshot.annualized else "",
            ])

    def should_enter(self, symbol: str) -> bool:
        """Check if funding conditions warrant opening a hedge.

        Args:
            symbol: Asset symbol.

        Returns:
            True if funding rate exceeds min_entry threshold.
        """
        state = self.states.get(symbol)
        if not state:
            return False

        threshold = self.min_entry.get(symbol, Decimal("0.00005"))

        # Use 24h average for entry decision (more stable than spot rate)
        if state.avg_rate_24h > 0:
            return state.avg_rate_24h >= threshold

        # Fall back to current rate if no 24h history yet
        return state.current_rate >= threshold

    def should_exit(self, symbol: str) -> bool:
        """Check if funding conditions warrant closing a hedge.

        Args:
            symbol: Asset symbol.

        Returns:
            True if negative funding sustained beyond exit_trigger duration.
        """
        state = self.states.get(symbol)
        if not state or state.negative_since is None:
            return False

        trigger = self.exit_triggers.get(symbol, {})
        exit_rate = Decimal(str(trigger.get("rate", -0.0001)))
        exit_hours = trigger.get("duration_hours", 48)

        # Check if rate is below exit threshold
        if state.current_rate > exit_rate:
            return False

        # Check if sustained for long enough
        negative_duration = datetime.utcnow() - state.negative_since
        return negative_duration >= timedelta(hours=exit_hours)

    def get_state(self, symbol: str) -> Optional[FundingState]:
        """Get the current funding state for a symbol.

        Args:
            symbol: Asset symbol.

        Returns:
            FundingState or None if not tracked.
        """
        return self.states.get(symbol)
