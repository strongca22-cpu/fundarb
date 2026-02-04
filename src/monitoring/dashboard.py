#!/usr/bin/env python3
"""
Status Dashboard

Purpose:
    Provides a local status view of the portfolio. Generates CLI/text
    reports showing positions, funding earned, hedge status, and risk
    metrics. Includes JLP delta-neutral hedge section.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-04

Notes:
    - CLI report mode for quick checks
    - Data pulled from PositionTracker and FundingMonitor
    - JLP section from JLPPositionTracker (optional)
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

    def __init__(self, config: dict, position_tracker=None, funding_monitor=None,
                 risk_manager=None, jlp_position_tracker=None):
        """Initialize dashboard.

        Args:
            config: Parsed settings.yaml config dict.
            position_tracker: PositionTracker instance.
            funding_monitor: FundingMonitor instance.
            risk_manager: RiskManager instance.
            jlp_position_tracker: JLPPositionTracker instance (optional).
        """
        self.config = config
        self.position_tracker = position_tracker
        self.funding_monitor = funding_monitor
        self.risk_manager = risk_manager
        self.jlp_position_tracker = jlp_position_tracker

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

        # JLP delta-neutral hedge section
        if self.jlp_position_tracker and self.jlp_position_tracker.latest_snapshot:
            snap = self.jlp_position_tracker.latest_snapshot
            lines.append("\n  JLP POSITION:")
            lines.append(f"  Value: ${snap.jlp_value_usd:,.2f} ({snap.jlp_balance:.4f} JLP @ ${snap.jlp_price:,.2f})")

            if snap.crypto_exposures:
                lines.append("\n  HEDGE STATUS:")
                lines.append(f"  {'Asset':<6} {'JLP Exp.':>12} {'Drift Short':>12} {'Hedge%':>8} {'Delta':>10}")
                lines.append(f"  {'-'*6} {'-'*12} {'-'*12} {'-'*8} {'-'*10}")

                total_exp = Decimal("0")
                total_short = Decimal("0")
                total_delta = Decimal("0")

                for asset in sorted(snap.crypto_exposures.keys()):
                    exp = snap.crypto_exposures.get(asset, Decimal("0"))
                    short = snap.drift_shorts.get(asset, Decimal("0"))
                    ratio = snap.hedge_ratios.get(asset, Decimal("0"))
                    delta = snap.net_deltas.get(asset, Decimal("0"))
                    total_exp += exp
                    total_short += short
                    total_delta += delta

                    lines.append(
                        f"  {asset:<6} "
                        f"${exp:>10,.2f} "
                        f"${short:>10,.2f} "
                        f"{ratio * 100:>6.1f}% "
                        f"${delta:>8,.2f}"
                    )

                # Totals row
                total_ratio = (total_short / total_exp * 100) if total_exp > 0 else Decimal("0")
                lines.append(
                    f"  {'Total':<6} "
                    f"${total_exp:>10,.2f} "
                    f"${total_short:>10,.2f} "
                    f"{total_ratio:>6.1f}% "
                    f"${total_delta:>8,.2f}"
                )

            lines.append(
                f"\n  Drift Margin: ${snap.drift_margin_usd:,.2f} | "
                f"Leverage: {snap.drift_leverage:.2f}x"
            )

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
