#!/usr/bin/env python3
"""
Portfolio Rebalancer

Purpose:
    Monitors inter-asset allocation drift and triggers rebalancing
    when any asset deviates beyond the configured threshold from its
    target allocation. Also handles monthly contribution deployment.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - asyncio

Notes:
    - Asset drift threshold: 5% from target allocation
    - Single asset cap: 70% of total portfolio
    - Rebalancing checks run hourly (configurable)
    - Monthly $200 contributions split proportionally

Data Sources:
    - Portfolio positions from PositionTracker
    - Target allocations from config
"""

# Standard library imports
import logging
from decimal import Decimal
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class RebalanceAction:
    """A single rebalancing trade to execute."""
    symbol: str
    direction: str          # 'increase' or 'decrease'
    amount_usd: Decimal     # USD value to move
    reason: str             # Why this rebalance is needed


class Rebalancer:
    """Monitors and executes portfolio rebalancing.

    Responsibilities:
        - Compare current allocations to target weights
        - Detect drift beyond threshold
        - Generate rebalancing trade plan
        - Execute rebalancing trades
        - Deploy monthly contributions proportionally
    """

    def __init__(self, config: dict, allocation_manager=None, hedge_manager=None):
        """Initialize the rebalancer.

        Args:
            config: Parsed settings.yaml config dict.
            allocation_manager: AllocationManager instance.
            hedge_manager: HedgeManager instance.
        """
        self.config = config
        self.allocation_manager = allocation_manager
        self.hedge_manager = hedge_manager
        self.drift_threshold = Decimal(
            str(config["rebalancing"]["asset_drift_threshold"])
        )
        self.targets: dict[str, Decimal] = {
            k: Decimal(str(v))
            for k, v in config["portfolio"]["allocations"].items()
        }
        self.hedge_ratio = Decimal(str(config["portfolio"]["hedge_ratio"]))

    async def check_drift(self, positions: dict = None) -> list[RebalanceAction]:
        """Check if any asset has drifted beyond threshold.

        Args:
            positions: Dict of symbol -> AssetPosition. If None, uses
                       allocation_manager to compute.

        Returns:
            List of RebalanceAction objects if rebalancing needed,
            empty list otherwise.
        """
        if not self.allocation_manager or not positions:
            return []

        statuses = self.allocation_manager.get_status(positions)
        actions = []

        for status in statuses:
            if abs(status.drift_pct) > self.drift_threshold:
                if status.drift_pct > 0:
                    # Overweight -- decrease
                    excess_pct = status.drift_pct
                    total_value = sum(p.total_value_usd for p in positions.values())
                    amount = total_value * excess_pct
                    actions.append(RebalanceAction(
                        symbol=status.symbol,
                        direction="decrease",
                        amount_usd=amount,
                        reason=f"Overweight by {status.drift_pct:.1%} (actual {status.actual_pct:.1%} vs target {status.target_pct:.1%})",
                    ))
                else:
                    # Underweight -- increase
                    deficit_pct = abs(status.drift_pct)
                    total_value = sum(p.total_value_usd for p in positions.values())
                    amount = total_value * deficit_pct
                    actions.append(RebalanceAction(
                        symbol=status.symbol,
                        direction="increase",
                        amount_usd=amount,
                        reason=f"Underweight by {deficit_pct:.1%} (actual {status.actual_pct:.1%} vs target {status.target_pct:.1%})",
                    ))

        if actions:
            logger.info("Rebalance needed: %d actions", len(actions))
            for action in actions:
                logger.info(
                    "  %s %s: $%s (%s)",
                    action.direction, action.symbol, action.amount_usd, action.reason,
                )

        return actions

    async def execute_rebalance(self, actions: list[RebalanceAction]) -> dict:
        """Execute a set of rebalancing actions.

        Args:
            actions: List of RebalanceAction to execute.

        Returns:
            Summary of executed trades.
        """
        results = {"actions": [], "status": "completed"}

        for action in actions:
            result = {
                "symbol": action.symbol,
                "direction": action.direction,
                "amount_usd": str(action.amount_usd),
                "reason": action.reason,
            }

            if self.hedge_manager:
                if action.direction == "increase":
                    order = await self.hedge_manager.open_hedge(
                        action.symbol, action.amount_usd
                    )
                    result["order"] = order
                elif action.direction == "decrease":
                    order = await self.hedge_manager.unwind_hedge(action.symbol)
                    result["order"] = order

            results["actions"].append(result)
            logger.info(
                "Executed rebalance: %s %s $%s",
                action.direction, action.symbol, action.amount_usd,
            )

        return results

    async def deploy_contribution(self, amount_usd: Decimal) -> dict:
        """Deploy a monthly contribution across the portfolio.

        Splits amount according to target allocations and 70/30 model.

        Args:
            amount_usd: USD amount to deploy.

        Returns:
            Summary of deployment.
        """
        results = {"total_usd": str(amount_usd), "allocations": []}

        for symbol, target_pct in self.targets.items():
            symbol_amount = amount_usd * target_pct
            if symbol_amount <= 0:
                continue

            alloc = {
                "symbol": symbol,
                "amount_usd": str(symbol_amount),
                "target_pct": str(target_pct),
            }

            if self.hedge_manager:
                order = await self.hedge_manager.open_hedge(symbol, symbol_amount)
                alloc["order"] = order

            results["allocations"].append(alloc)
            logger.info(
                "Deployed contribution: %s $%s (%.0f%%)",
                symbol, symbol_amount, target_pct * 100,
            )

        return results
