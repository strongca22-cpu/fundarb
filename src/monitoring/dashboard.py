#!/usr/bin/env python3
"""
Status Dashboard

Purpose:
    Provides a local status view of the portfolio. Generates CLI/text
    reports showing positions, funding earned, hedge status, and risk
    metrics.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Notes:
    - CLI report mode for quick checks
    - Data pulled from PositionTracker and FundingMonitor
    - Web dashboard deferred to future iteration
"""

# Standard library imports
import logging
from datetime import datetime
from decimal import Decimal

logger = logging.getLogger(__name__)


class Dashboard:
    """Portfolio status dashboard and reporting.

    Responsibilities:
        - Aggregate data from position tracker and funding monitor
        - Generate text-based status reports
        - Provide CLI-friendly output for quick checks
    """

    def __init__(self, config: dict, position_tracker=None, funding_monitor=None, risk_manager=None):
        """Initialize dashboard.

        Args:
            config: Parsed settings.yaml config dict.
            position_tracker: PositionTracker instance.
            funding_monitor: FundingMonitor instance.
            risk_manager: RiskManager instance.
        """
        self.config = config
        self.position_tracker = position_tracker
        self.funding_monitor = funding_monitor
        self.risk_manager = risk_manager

    async def generate_report(self) -> str:
        """Generate a text-based portfolio status report.

        Returns:
            Formatted status report string.
        """
        now = datetime.utcnow()
        lines = []
        lines.append("=" * 60)
        lines.append(f"  FUNDING ARB BOT - STATUS REPORT")
        lines.append(f"  {now.strftime('%Y-%m-%d %H:%M:%S')} UTC")
        lines.append("=" * 60)

        # Portfolio summary
        positions = {}
        total_value = Decimal("0")
        if self.position_tracker:
            positions = self.position_tracker.positions
            total_value = sum(p.total_value_usd for p in positions.values())

        lines.append(f"\n  Portfolio Value: ${total_value:,.2f}")
        lines.append(f"  Tracked Assets: {len(positions)}")

        # Per-asset breakdown
        if positions:
            lines.append("\n  POSITIONS:")
            lines.append(f"  {'Asset':<6} {'Spot':>12} {'Perp':>12} {'Delta':>12} {'Hedge%':>8}")
            lines.append(f"  {'-'*6} {'-'*12} {'-'*12} {'-'*12} {'-'*8}")

            for symbol, pos in positions.items():
                hedged_pct = Decimal("0")
                if pos.spot_value_usd > 0:
                    hedged_pct = pos.perp_notional_usd / pos.spot_value_usd * 100
                lines.append(
                    f"  {symbol:<6} "
                    f"${pos.spot_value_usd:>10,.2f} "
                    f"${pos.perp_notional_usd:>10,.2f} "
                    f"${pos.net_delta_usd:>10,.2f} "
                    f"{hedged_pct:>6.1f}%"
                )

        # Funding rates
        if self.funding_monitor:
            lines.append("\n  FUNDING RATES:")
            lines.append(f"  {'Asset':<6} {'Current':>12} {'24h Avg':>12} {'7d Avg':>12} {'Ann.':>10}")
            lines.append(f"  {'-'*6} {'-'*12} {'-'*12} {'-'*12} {'-'*10}")

            for symbol, state in self.funding_monitor.states.items():
                annualized = state.current_rate * 3 * 365 * 100  # per-8hr to annual %
                lines.append(
                    f"  {symbol:<6} "
                    f"{state.current_rate:>11.6f}% "
                    f"{state.avg_rate_24h:>11.6f}% "
                    f"{state.avg_rate_7d:>11.6f}% "
                    f"{annualized:>8.2f}%"
                )

                # Entry/exit signals
                if self.funding_monitor.should_enter(symbol):
                    lines.append(f"         -> ENTRY signal active")
                if self.funding_monitor.should_exit(symbol):
                    lines.append(f"         -> EXIT signal active")

        # Risk status
        if self.risk_manager:
            try:
                risk_report = await self.risk_manager.assess()
                lines.append(f"\n  RISK STATUS: {risk_report.level.value.upper()}")
                lines.append(f"  Margin Ratio: {risk_report.margin_ratio:.1%}")
                lines.append(f"  Leverage: {risk_report.leverage:.2f}x")
                lines.append(f"  Largest Position: {risk_report.largest_position_pct:.1%}")
                if risk_report.warnings:
                    lines.append("  Warnings:")
                    for w in risk_report.warnings:
                        lines.append(f"    - {w}")
            except Exception as e:
                lines.append(f"\n  RISK STATUS: Error ({e})")

        lines.append("\n" + "=" * 60)
        return "\n".join(lines)

    async def start_server(self) -> None:
        """Start the web dashboard server (deferred to future iteration)."""
        logger.info("Web dashboard not yet implemented. Use CLI report mode.")

    async def stop_server(self) -> None:
        """Stop the web dashboard server."""
        pass
