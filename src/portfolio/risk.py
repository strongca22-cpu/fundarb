#!/usr/bin/env python3
"""
Risk Manager

Purpose:
    Enforces risk limits and safety checks across the portfolio.
    Monitors leverage, margin ratios, position sizes, and overall
    exposure to prevent excessive risk. Includes JLP/Drift-specific
    risk checks for the delta-neutral hedge strategy.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-04

Notes:
    - Max leverage: 1.0x (no leverage on CEX perp side)
    - Min margin ratio: 20% on Hyperliquid
    - Position limits vary by asset (see config)
    - Single asset cannot exceed 70% of portfolio
    - JLP/Drift: max leverage 3x, min margin 20%, max net delta 5%

Data Sources:
    - Hyperliquid margin data
    - Drift margin/leverage data
    - Portfolio positions from PositionTracker
    - JLP positions from JLPPositionTracker
    - Limits from config/settings.yaml
"""

# Standard library imports
import logging
from decimal import Decimal
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    """Risk assessment levels."""
    OK = "ok"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class RiskReport:
    """Risk assessment for the portfolio."""
    level: RiskLevel
    margin_ratio: Decimal
    leverage: Decimal
    largest_position_pct: Decimal
    warnings: list[str] = field(default_factory=list)


class RiskManager:
    """Monitors and enforces portfolio risk limits.

    Responsibilities:
        - Check margin ratio on Hyperliquid
        - Enforce position size limits per asset
        - Enforce single-asset concentration limits
        - Verify leverage stays at or below 1.0x
        - Block trades that would violate risk limits
        - Emit alerts at warning/critical levels
    """

    def __init__(self, config: dict, hyperliquid=None, position_tracker=None):
        """Initialize risk manager.

        Args:
            config: Parsed settings.yaml config dict.
            hyperliquid: HyperliquidClient instance (for margin data).
            position_tracker: PositionTracker instance.
        """
        self.config = config
        self.hyperliquid = hyperliquid
        self.position_tracker = position_tracker
        self.max_leverage = Decimal(str(config["risk"]["max_leverage"]))
        self.min_margin_ratio = Decimal(str(config["risk"]["min_margin_ratio"]))
        self.max_position_usd: dict[str, Decimal] = {}
        for k, v in config["risk"].get("max_position_usd", {}).items():
            if v is not None:
                self.max_position_usd[k] = Decimal(str(v))
        self.max_single_asset_pct = Decimal(
            str(config.get("rebalancing", {}).get("max_single_asset_pct", 0.70))
        )

    async def assess(self) -> RiskReport:
        """Run a full risk assessment of the portfolio.

        Returns:
            RiskReport with current level and any warnings.
        """
        warnings = []
        level = RiskLevel.OK

        # Get margin ratio from Hyperliquid
        margin_ratio = Decimal("1")
        if self.hyperliquid:
            try:
                margin_ratio = await self.hyperliquid.get_margin_ratio()
            except Exception as e:
                warnings.append(f"Failed to get margin ratio: {e}")
                level = RiskLevel.WARNING

        # Check margin thresholds
        if margin_ratio < self.min_margin_ratio:
            warnings.append(
                f"Margin ratio {margin_ratio:.2%} below minimum {self.min_margin_ratio:.2%}"
            )
            level = RiskLevel.CRITICAL
        elif margin_ratio < self.min_margin_ratio * Decimal("1.5"):
            warnings.append(
                f"Margin ratio {margin_ratio:.2%} approaching minimum"
            )
            if level == RiskLevel.OK:
                level = RiskLevel.WARNING

        # Analyze positions
        leverage = Decimal("0")
        largest_pct = Decimal("0")
        positions = {}

        if self.position_tracker:
            positions = self.position_tracker.positions

        total_value = sum(p.total_value_usd for p in positions.values()) if positions else Decimal("0")
        total_perp_notional = sum(p.perp_notional_usd for p in positions.values()) if positions else Decimal("0")

        # Calculate leverage (perp notional / total equity)
        if total_value > 0:
            leverage = total_perp_notional / total_value

        if leverage > self.max_leverage:
            warnings.append(
                f"Leverage {leverage:.2f}x exceeds max {self.max_leverage:.2f}x"
            )
            level = RiskLevel.CRITICAL

        # Check position sizes and concentration
        for symbol, pos in positions.items():
            # Check absolute position limit
            max_usd = self.max_position_usd.get(
                symbol,
                self.max_position_usd.get("default")
            )
            if max_usd and pos.total_value_usd > max_usd:
                warnings.append(
                    f"{symbol} position ${pos.total_value_usd} exceeds max ${max_usd}"
                )
                if level == RiskLevel.OK:
                    level = RiskLevel.WARNING

            # Check concentration
            if total_value > 0:
                pct = pos.total_value_usd / total_value
                if pct > largest_pct:
                    largest_pct = pct
                if pct > self.max_single_asset_pct:
                    warnings.append(
                        f"{symbol} concentration {pct:.1%} exceeds max {self.max_single_asset_pct:.1%}"
                    )
                    if level == RiskLevel.OK:
                        level = RiskLevel.WARNING

        return RiskReport(
            level=level,
            margin_ratio=margin_ratio,
            leverage=leverage,
            largest_position_pct=largest_pct,
            warnings=warnings,
        )

    async def assess_jlp(self, jlp_position_tracker=None) -> list[str]:
        """Run JLP/Drift-specific risk checks.

        Args:
            jlp_position_tracker: JLPPositionTracker with latest snapshot.

        Returns:
            List of warning strings (empty if all OK).
        """
        warnings = []
        if not jlp_position_tracker or not jlp_position_tracker.latest_snapshot:
            return warnings

        snap = jlp_position_tracker.latest_snapshot

        # Skip checks if no JLP position exists
        if snap.jlp_value_usd <= 0:
            return warnings

        jlp_config = self.config.get("jlp_strategy", {}).get("risk", {})
        max_drift_leverage = Decimal(str(jlp_config.get("max_leverage", 3.0)))
        min_drift_margin = Decimal(str(jlp_config.get("min_margin_ratio", 0.20)))
        max_net_delta_pct = Decimal(str(jlp_config.get("max_net_delta_pct", 0.05)))

        # Drift leverage check
        if snap.drift_leverage > max_drift_leverage:
            warnings.append(
                f"CRITICAL: Drift leverage {snap.drift_leverage:.2f}x exceeds max {max_drift_leverage:.2f}x"
            )

        # Drift margin ratio check
        if snap.drift_margin_usd > 0:
            total_short = sum(snap.drift_shorts.values())
            if total_short > 0:
                margin_ratio = snap.drift_margin_usd / total_short
                if margin_ratio < min_drift_margin:
                    warnings.append(
                        f"CRITICAL: Drift margin ratio {margin_ratio:.1%} below minimum {min_drift_margin:.1%}"
                    )

        # Per-asset hedge drift check (>10% = WARNING)
        for asset, ratio in snap.hedge_ratios.items():
            drift = abs(ratio - Decimal("1.0"))
            if drift > Decimal("0.10"):
                warnings.append(
                    f"WARNING: {asset} hedge ratio {ratio:.1%} (10%+ drift from target)"
                )

        # Total net delta check
        if snap.jlp_value_usd > 0:
            total_abs_delta = sum(abs(d) for d in snap.net_deltas.values())
            delta_pct = total_abs_delta / snap.jlp_value_usd
            if delta_pct > max_net_delta_pct:
                warnings.append(
                    f"WARNING: Net delta ${total_abs_delta:,.2f} = {delta_pct:.1%} of JLP value (>{max_net_delta_pct:.1%} threshold)"
                )

        return warnings

    def check_trade(self, symbol: str, notional_usd: Decimal) -> tuple[bool, str]:
        """Pre-trade risk check.

        Args:
            symbol: Asset symbol.
            notional_usd: Proposed trade notional.

        Returns:
            Tuple of (allowed: bool, reason: str).
        """
        # Check absolute position limit
        max_usd = self.max_position_usd.get(
            symbol,
            self.max_position_usd.get("default")
        )

        if max_usd:
            # Get current position size
            current_pos = Decimal("0")
            if self.position_tracker:
                pos = self.position_tracker.positions.get(symbol)
                if pos:
                    current_pos = pos.total_value_usd

            if current_pos + notional_usd > max_usd:
                return (
                    False,
                    f"{symbol}: ${current_pos + notional_usd} would exceed max ${max_usd}",
                )

        return (True, "ok")
