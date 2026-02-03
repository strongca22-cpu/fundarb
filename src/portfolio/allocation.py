#!/usr/bin/env python3
"""
Asset Allocation Manager

Purpose:
    Manages target allocations across assets and phases.
    Tracks actual vs target allocation and provides the data
    needed by the Rebalancer to make adjustment decisions.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Notes:
    - Phase 1: BTC 100%
    - Phase 2: BTC 60%, ETH 40%
    - Phase 3: BTC 55%, ETH 30%, SOL 15%
    - Allocations are configurable in settings.yaml

Data Sources:
    - Target weights: config/settings.yaml
    - Actual weights: computed from PositionTracker
"""

# Standard library imports
import logging
from decimal import Decimal
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class AllocationStatus:
    """Current vs target allocation for one asset."""
    symbol: str
    target_pct: Decimal
    actual_pct: Decimal
    drift_pct: Decimal          # actual - target
    value_usd: Decimal


class AllocationManager:
    """Computes and tracks portfolio allocation vs targets.

    Responsibilities:
        - Load target allocations from config
        - Compute actual allocations from live positions
        - Report drift per asset
        - Validate allocation constraints (max per asset)
    """

    def __init__(self, config: dict):
        """Initialize allocation manager.

        Args:
            config: Parsed settings.yaml config dict.
        """
        self.config = config
        self.targets: dict[str, Decimal] = {
            k: Decimal(str(v))
            for k, v in config["portfolio"]["allocations"].items()
        }
        self.max_allocation: dict[str, Decimal] = {}
        for k, v in config["portfolio"].get("max_allocation", {}).items():
            self.max_allocation[k] = Decimal(str(v))

    def get_status(self, positions: dict) -> list[AllocationStatus]:
        """Compute allocation status for all assets.

        Args:
            positions: Dict of symbol -> AssetPosition.

        Returns:
            List of AllocationStatus, one per asset.
        """
        # Calculate total portfolio value
        total_value = Decimal("0")
        for pos in positions.values():
            total_value += pos.total_value_usd

        results = []
        for symbol, target_pct in self.targets.items():
            pos = positions.get(symbol)
            value_usd = pos.total_value_usd if pos else Decimal("0")
            actual_pct = (value_usd / total_value) if total_value > 0 else Decimal("0")
            drift_pct = actual_pct - target_pct

            results.append(AllocationStatus(
                symbol=symbol,
                target_pct=target_pct,
                actual_pct=actual_pct,
                drift_pct=drift_pct,
                value_usd=value_usd,
            ))

        return results

    def validate_allocation(self, symbol: str, proposed_pct: Decimal) -> bool:
        """Check if a proposed allocation is within limits.

        Args:
            symbol: Asset symbol.
            proposed_pct: Proposed allocation percentage.

        Returns:
            True if within configured max_allocation limit.
        """
        max_pct = self.max_allocation.get(
            symbol,
            self.max_allocation.get("default", Decimal("0.15"))
        )
        if proposed_pct > max_pct:
            logger.warning(
                "%s proposed allocation %.1f%% exceeds max %.1f%%",
                symbol, proposed_pct * 100, max_pct * 100,
            )
            return False
        return True
