#!/usr/bin/env python3
"""
Hedge Manager (70/30 Model)

Purpose:
    Manages the delta-neutral hedge for each asset. Ensures the 70/30
    split between hedged (spot + short perp) and unhedged (spot only)
    positions. Detects and corrects hedge drift.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - asyncio

Notes:
    - Per the plan: 70% hedged = 35% spot + 35% short perp
    - 30% unhedged = 30% spot only
    - Hedge drift threshold: 10% before adjustment
    - Unwind order: close perp first, then decide on spot

Data Sources:
    - Exchange position data (Coinbase + Hyperliquid)
    - Current prices for delta calculation
"""

# Standard library imports
import logging
from decimal import Decimal
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class HedgeStatus:
    """Current hedge state for a single asset."""
    symbol: str
    spot_value_usd: Decimal         # Total spot held (Coinbase)
    perp_notional_usd: Decimal      # Short perp notional (Hyperliquid)
    hedged_pct: Decimal             # Actual hedged percentage
    unhedged_pct: Decimal           # Actual unhedged percentage
    delta_usd: Decimal              # Net dollar delta (should be ~0 for hedged)
    drift_pct: Decimal              # Deviation from target 70/30


class HedgeManager:
    """Manages the 70/30 hedged/unhedged ratio for each asset.

    Responsibilities:
        - Calculate current hedge ratios from live positions
        - Detect drift beyond configured threshold
        - Execute hedge adjustments (add/reduce perp or spot)
        - Handle position entry (open hedge) and exit (unwind hedge)
    """

    def __init__(self, config: dict, coinbase=None, hyperliquid=None):
        """Initialize hedge manager.

        Args:
            config: Parsed settings.yaml config dict.
            coinbase: CoinbaseClient instance.
            hyperliquid: HyperliquidClient instance.
        """
        self.config = config
        self.coinbase = coinbase
        self.hyperliquid = hyperliquid
        self.target_hedged = Decimal(str(config["portfolio"]["hedge_ratio"]))
        self.target_unhedged = Decimal(str(config["portfolio"]["unhedged_ratio"]))
        self.drift_threshold = Decimal(
            str(config.get("rebalancing", {}).get("hedge_drift_threshold", 0.10))
        )

    async def get_status(self, symbol: str) -> HedgeStatus:
        """Calculate current hedge status for an asset.

        Args:
            symbol: Asset symbol (e.g. 'BTC').

        Returns:
            HedgeStatus with current ratios and drift.
        """
        spot_value = Decimal("0")
        perp_notional = Decimal("0")

        # Get spot value from Coinbase
        if self.coinbase:
            try:
                spot_qty = await self.coinbase.get_balance(symbol)
                if spot_qty > 0:
                    spot_price = await self.coinbase.get_price(f"{symbol}/USD")
                    spot_value = spot_qty * spot_price
            except Exception as e:
                logger.warning("Failed to get %s spot value: %s", symbol, e)

        # Get perp notional from Hyperliquid
        if self.hyperliquid:
            try:
                position = await self.hyperliquid.get_position(symbol)
                perp_notional = abs(position.get("notional", Decimal("0")))
            except Exception as e:
                logger.warning("Failed to get %s perp position: %s", symbol, e)

        # Total exposure = all spot
        total_exposure = spot_value
        if total_exposure == 0:
            return HedgeStatus(
                symbol=symbol,
                spot_value_usd=spot_value,
                perp_notional_usd=perp_notional,
                hedged_pct=Decimal("0"),
                unhedged_pct=Decimal("0"),
                delta_usd=Decimal("0"),
                drift_pct=Decimal("0"),
            )

        # Hedged portion = perp notional / total spot
        # The perp shorts offset part of the spot, making that portion delta-neutral
        hedged_pct = min(perp_notional / total_exposure, Decimal("1"))
        unhedged_pct = Decimal("1") - hedged_pct

        # Net delta: spot value minus perp short notional
        # If perfectly hedged at 70%, delta = 30% of spot (the unhedged portion)
        delta_usd = spot_value - perp_notional

        # Drift from target
        drift_pct = abs(hedged_pct - self.target_hedged)

        return HedgeStatus(
            symbol=symbol,
            spot_value_usd=spot_value,
            perp_notional_usd=perp_notional,
            hedged_pct=hedged_pct,
            unhedged_pct=unhedged_pct,
            delta_usd=delta_usd,
            drift_pct=drift_pct,
        )

    def needs_adjustment(self, status: HedgeStatus) -> bool:
        """Check if a hedge position has drifted beyond threshold.

        Args:
            status: Current HedgeStatus.

        Returns:
            True if drift exceeds configured threshold.
        """
        return status.drift_pct > self.drift_threshold

    async def open_hedge(self, symbol: str, total_usd: Decimal) -> dict:
        """Open a new hedged position for an asset.

        Deploys capital in 70/30 split:
        - 70% hedged: buys spot + opens short perp
        - 30% unhedged: buys spot only

        Args:
            symbol: Asset symbol.
            total_usd: Total USD to deploy.

        Returns:
            Summary of orders placed.
        """
        hedged_usd = total_usd * self.target_hedged
        unhedged_usd = total_usd * self.target_unhedged

        # For the hedged portion: half goes to spot, half to perp margin
        spot_buy_usd = (hedged_usd / 2) + unhedged_usd  # Total spot
        perp_notional = hedged_usd / 2  # Short perp notional

        results = {"symbol": symbol, "total_usd": str(total_usd), "orders": []}

        # Buy spot
        if self.coinbase:
            spot_order = await self.coinbase.buy(f"{symbol}/USD", spot_buy_usd)
            results["orders"].append({"type": "spot_buy", "result": spot_order})

        # Open short perp
        if self.hyperliquid:
            perp_order = await self.hyperliquid.open_short(symbol, perp_notional)
            results["orders"].append({"type": "perp_short", "result": perp_order})

        logger.info(
            "Opened hedge for %s: $%s total (spot: $%s, perp: $%s)",
            symbol, total_usd, spot_buy_usd, perp_notional,
        )
        return results

    async def unwind_hedge(self, symbol: str) -> dict:
        """Close the hedged portion of a position.

        Process: close perp first, keep spot (per plan).

        Args:
            symbol: Asset symbol.

        Returns:
            Summary of orders placed.
        """
        results = {"symbol": symbol, "orders": []}

        # Close perp first
        if self.hyperliquid:
            perp_order = await self.hyperliquid.close_short(symbol)
            results["orders"].append({"type": "perp_close", "result": perp_order})

        logger.info("Unwound hedge for %s (perp closed, spot kept)", symbol)
        return results

    async def adjust_drift(self, symbol: str) -> dict:
        """Correct hedge ratio drift for an asset.

        Args:
            symbol: Asset symbol.

        Returns:
            Summary of adjustments made, or empty if no action needed.
        """
        status = await self.get_status(symbol)

        if not self.needs_adjustment(status):
            return {"symbol": symbol, "action": "none", "drift": str(status.drift_pct)}

        # Calculate required perp adjustment
        target_perp = status.spot_value_usd * self.target_hedged
        current_perp = status.perp_notional_usd
        adjustment = target_perp - current_perp

        results = {"symbol": symbol, "action": "adjust", "adjustment_usd": str(adjustment)}

        if adjustment > 0:
            # Need more short perp
            if self.hyperliquid:
                order = await self.hyperliquid.open_short(symbol, adjustment)
                results["order"] = order
            logger.info("Increased %s hedge by $%s", symbol, adjustment)
        elif adjustment < 0:
            # Need less short perp (reduce position)
            reduce_notional = abs(adjustment)
            if self.hyperliquid:
                price = await self.hyperliquid.get_price(symbol)
                reduce_qty = reduce_notional / price
                order = await self.hyperliquid.close_short(symbol, reduce_qty)
                results["order"] = order
            logger.info("Reduced %s hedge by $%s", symbol, reduce_notional)

        return results
