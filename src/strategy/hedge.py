#!/usr/bin/env python3
"""
Hedge Managers

Purpose:
    Manages delta-neutral hedging for portfolio positions.

    1. HedgeManager: Original 70/30 model for CEX spot + perp.
    2. JLPHedgeManager: Multi-asset delta-neutral hedge for JLP on
       Jupiter (Solana) with Drift Protocol perp shorts.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-04

Dependencies:
    - asyncio

Notes:
    HedgeManager (original):
    - Per the plan: 70% hedged = 35% spot + 35% short perp
    - 30% unhedged = 30% spot only
    - Hedge drift threshold: 10% before adjustment
    - Unwind order: close perp first, then decide on spot

    JLPHedgeManager (new):
    - JLP holds SOL/ETH/BTC/stables; crypto portion needs hedging
    - Short equivalent notional on Drift for each crypto asset
    - Target 100% of crypto exposure hedged (configurable)
    - Per-asset drift threshold: 5% before rebalance

Data Sources:
    - Exchange position data (Coinbase + Hyperliquid, Drift)
    - JLP balance and composition (Jupiter/Solana RPC)
    - Current prices from Drift oracles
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


# ---------------------------------------------------------------------------
# JLP Delta-Neutral Hedge Manager
# ---------------------------------------------------------------------------

# Map JLP component assets to Drift perp symbols
_JLP_ASSET_TO_DRIFT = {
    "SOL": "SOL-PERP",
    "ETH": "ETH-PERP",
    "BTC": "BTC-PERP",
}


@dataclass
class JLPHedgeStatus:
    """Current hedge state across all JLP crypto components."""

    jlp_value_usd: Decimal
    crypto_exposures: dict          # {SOL: $val, ETH: $val, BTC: $val}
    drift_shorts: dict              # {SOL: $notional, ETH: $notional, BTC: $notional}
    hedge_ratios: dict              # {SOL: 0.98, ETH: 1.02, BTC: 0.95}
    net_deltas: dict                # {SOL: $50, ETH: -$20, BTC: $30}
    total_net_delta: Decimal        # Sum of absolute deltas
    needs_rebalance: bool           # Any asset beyond drift threshold
    drift_margin_usd: Decimal       # Collateral on Drift
    drift_leverage: Decimal         # Current Drift leverage


class JLPHedgeManager:
    """Manages per-asset delta-neutral hedge for JLP via Drift shorts.

    Responsibilities:
        - Compute per-asset hedge ratio: drift_short / jlp_exposure
        - Detect drift beyond configured threshold for any asset
        - Calculate required adjustments per asset
        - Execute Drift orders (dry_run: log only)
    """

    def __init__(self, config: dict, jlp_tracker=None, drift_client=None):
        """Initialize JLP hedge manager.

        Args:
            config: jlp_strategy config section from settings.yaml.
            jlp_tracker: JLPTracker instance for position/exposure data.
            drift_client: DriftPerpClient instance for perp positions/orders.
        """
        self.jlp_tracker = jlp_tracker
        self.drift_client = drift_client

        hedge_cfg = config.get("hedge", {})
        self.target_hedge = Decimal(str(hedge_cfg.get("target_hedge_pct", 1.0)))
        self.drift_threshold = Decimal(str(hedge_cfg.get("drift_threshold_pct", 0.05)))

        risk_cfg = config.get("risk", {})
        self.max_leverage = Decimal(str(risk_cfg.get("max_leverage", 3.0)))
        self.min_margin_ratio = Decimal(str(risk_cfg.get("min_margin_ratio", 0.20)))
        self.max_net_delta_pct = Decimal(str(risk_cfg.get("max_net_delta_pct", 0.05)))

    async def get_status(self, jlp_price_override: Optional[Decimal] = None) -> JLPHedgeStatus:
        """Calculate current hedge status across all JLP crypto assets.

        Args:
            jlp_price_override: Optional manual JLP price for valuation.

        Returns:
            JLPHedgeStatus with per-asset ratios and deltas.
        """
        # Get JLP position and crypto exposures
        jlp_position = await self.jlp_tracker.get_position(jlp_price_override)
        crypto_exposures = jlp_position.crypto_exposure  # {SOL: $val, ...}
        jlp_value = jlp_position.value_usd

        # Get Drift short positions for each crypto asset
        drift_shorts: dict[str, Decimal] = {}
        for asset, drift_symbol in _JLP_ASSET_TO_DRIFT.items():
            if asset in crypto_exposures:
                try:
                    pos = await self.drift_client.get_position(drift_symbol)
                    drift_shorts[asset] = abs(pos.get("notional", Decimal("0")))
                except Exception as e:
                    logger.warning("Failed to get Drift %s position: %s", drift_symbol, e)
                    drift_shorts[asset] = Decimal("0")

        # Calculate per-asset hedge ratios and net deltas
        hedge_ratios: dict[str, Decimal] = {}
        net_deltas: dict[str, Decimal] = {}
        needs_rebalance = False

        for asset in crypto_exposures:
            exposure = crypto_exposures[asset]
            short = drift_shorts.get(asset, Decimal("0"))

            if exposure > 0:
                ratio = short / exposure
                hedge_ratios[asset] = ratio
                delta = exposure - short
                net_deltas[asset] = delta

                # Check if this asset's hedge has drifted beyond threshold
                ratio_drift = abs(ratio - self.target_hedge)
                if ratio_drift > self.drift_threshold:
                    needs_rebalance = True
            else:
                hedge_ratios[asset] = Decimal("0")
                net_deltas[asset] = Decimal("0")

        total_net_delta = sum(abs(d) for d in net_deltas.values())

        # Get Drift account metrics
        drift_margin = Decimal("0")
        drift_leverage = Decimal("0")
        if self.drift_client:
            try:
                drift_margin = await self.drift_client.get_balance()
            except Exception:
                pass
            try:
                drift_leverage = await self.drift_client.get_leverage()
            except Exception:
                pass

        return JLPHedgeStatus(
            jlp_value_usd=jlp_value,
            crypto_exposures=crypto_exposures,
            drift_shorts=drift_shorts,
            hedge_ratios=hedge_ratios,
            net_deltas=net_deltas,
            total_net_delta=total_net_delta,
            needs_rebalance=needs_rebalance,
            drift_margin_usd=drift_margin,
            drift_leverage=drift_leverage,
        )

    def needs_adjustment(self, status: JLPHedgeStatus) -> bool:
        """Check if any asset's hedge has drifted beyond threshold.

        Args:
            status: Current JLPHedgeStatus.

        Returns:
            True if any asset needs rebalancing.
        """
        return status.needs_rebalance

    async def calculate_adjustments(self, status: JLPHedgeStatus) -> list[dict]:
        """Calculate required Drift order adjustments per asset.

        Args:
            status: Current JLPHedgeStatus.

        Returns:
            List of {asset, drift_symbol, direction, notional_usd} dicts
            for each asset needing adjustment.
        """
        adjustments = []

        for asset, exposure in status.crypto_exposures.items():
            if exposure <= 0:
                continue

            target_short = exposure * self.target_hedge
            current_short = status.drift_shorts.get(asset, Decimal("0"))
            diff = target_short - current_short

            drift_symbol = _JLP_ASSET_TO_DRIFT.get(asset)
            if not drift_symbol:
                continue

            # Only adjust if beyond threshold
            ratio = status.hedge_ratios.get(asset, Decimal("0"))
            ratio_drift = abs(ratio - self.target_hedge)
            if ratio_drift <= self.drift_threshold:
                continue

            if diff > 0:
                # Need more short exposure
                adjustments.append({
                    "asset": asset,
                    "drift_symbol": drift_symbol,
                    "direction": "increase_short",
                    "notional_usd": diff,
                })
            elif diff < 0:
                # Need less short exposure (close some)
                adjustments.append({
                    "asset": asset,
                    "drift_symbol": drift_symbol,
                    "direction": "reduce_short",
                    "notional_usd": abs(diff),
                })

        return adjustments

    async def adjust_hedges(self, adjustments: list[dict]) -> list[dict]:
        """Execute hedge adjustments on Drift.

        Args:
            adjustments: List from calculate_adjustments().

        Returns:
            List of order results.
        """
        results = []

        for adj in adjustments:
            symbol = adj["drift_symbol"]
            notional = adj["notional_usd"]
            direction = adj["direction"]

            try:
                if direction == "increase_short":
                    result = await self.drift_client.open_short(symbol, notional)
                elif direction == "reduce_short":
                    price = await self.drift_client.get_price(symbol)
                    quantity = notional / price if price > 0 else Decimal("0")
                    result = await self.drift_client.close_short(symbol, quantity)
                else:
                    result = {"error": f"Unknown direction: {direction}"}

                result["asset"] = adj["asset"]
                result["direction"] = direction
                results.append(result)
            except Exception as e:
                logger.error("Failed to adjust %s hedge: %s", adj["asset"], e)
                results.append({
                    "asset": adj["asset"],
                    "direction": direction,
                    "error": str(e),
                })

        return results
