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

    def get_status(self, positions: dict) -> list[AllocationStatus]:
        """Compute allocation status for all assets.

        Args:
            positions: Dict of symbol -> AssetPosition.

        Returns:
            List of AllocationStatus, one per asset.
        """
        raise NotImplementedError

    def validate_allocation(self, symbol: str, proposed_pct: Decimal) -> bool:
        """Check if a proposed allocation is within limits.

        Args:
            symbol: Asset symbol.
            proposed_pct: Proposed allocation percentage.

        Returns:
            True if within configured max_allocation limit.
        """
        raise NotImplementedError
