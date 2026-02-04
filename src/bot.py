#!/usr/bin/env python3
"""
Main Bot Entry Point

Purpose:
    Orchestrates the funding rate arbitrage bot. Initializes exchange
    connectors, portfolio manager, strategy engines, and monitoring.
    Runs the main event loop that coordinates all subsystems.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-04

Dependencies:
    - pyyaml
    - ccxt
    - asyncio

Usage:
    python -m src.bot --config config/settings.yaml

Notes:
    - Requires exchange API credentials via environment variables
    - See config/settings.yaml for all configurable parameters
    - Runs in dry-run mode by default (no live trades)
"""

# Standard library imports
import os
import re
import asyncio
import logging
import signal
import argparse
from datetime import datetime
from pathlib import Path

# Third-party imports
import yaml
from dotenv import load_dotenv

load_dotenv()

# Local imports
from src.exchanges.coinbase import CoinbaseClient
from src.exchanges.hyperliquid import HyperliquidClient
from src.strategy.funding import FundingMonitor
from src.strategy.hedge import HedgeManager, JLPHedgeManager
from src.strategy.rebalance import Rebalancer
from src.portfolio.positions import PositionTracker, JLPPositionTracker
from src.portfolio.allocation import AllocationManager
from src.portfolio.risk import RiskManager, RiskLevel
from src.monitoring.alerts import AlertManager, Alert, AlertSeverity
from src.monitoring.dashboard import Dashboard
from src.exchanges.drift import DriftPerpClient
from src.exchanges.jupiter import JLPTracker

# Constants
DEFAULT_CONFIG_PATH = Path("config/settings.yaml")
POSITION_REFRESH_SECONDS = 60
SNAPSHOT_SAVE_INTERVAL = 300  # Save snapshot every 5 minutes

logger = logging.getLogger(__name__)


def _resolve_env_vars(value):
    """Recursively resolve ${ENV_VAR} placeholders in config values.

    Args:
        value: Config value (str, dict, list, or other).

    Returns:
        Value with env vars resolved.
    """
    if isinstance(value, str):
        pattern = r'\$\{([^}]+)\}'
        matches = re.findall(pattern, value)
        for var_name in matches:
            env_val = os.environ.get(var_name, "")
            value = value.replace(f"${{{var_name}}}", env_val)
        return value
    elif isinstance(value, dict):
        return {k: _resolve_env_vars(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [_resolve_env_vars(item) for item in value]
    return value


def load_config(config_path: Path) -> dict:
    """Load and validate configuration from YAML file.

    Args:
        config_path: Path to the settings.yaml file.

    Returns:
        Parsed configuration dictionary with env vars resolved.
    """
    config_path = Path(config_path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path) as f:
        config = yaml.safe_load(f)

    # Resolve environment variables
    config = _resolve_env_vars(config)

    # Validate required sections
    required_sections = ["exchanges", "portfolio", "funding", "rebalancing", "risk"]
    for section in required_sections:
        if section not in config:
            raise ValueError(f"Missing required config section: {section}")

    logger.info("Config loaded from %s", config_path)
    return config


async def run(config: dict) -> None:
    """Main async event loop for the arbitrage bot.

    Lifecycle:
        1. Initialize exchange connectors
        2. Load / restore portfolio state
        3. Start funding rate monitor
        4. Start hedge & rebalance engines
        5. Start monitoring / alerting
        6. Run until shutdown signal

    Args:
        config: Parsed configuration dictionary.
    """
    # --- Initialize exchange connectors ---
    cb_config = config["exchanges"]["coinbase"]
    coinbase = CoinbaseClient(
        api_key=cb_config.get("api_key", ""),
        api_secret=cb_config.get("api_secret", ""),
        sandbox=cb_config.get("sandbox", True),
        dry_run=True,
    )

    hl_config = config["exchanges"]["hyperliquid"]
    hyperliquid = HyperliquidClient(
        wallet_address=hl_config.get("wallet_address", ""),
        private_key=hl_config.get("api_secret", ""),
        testnet=hl_config.get("testnet", True),
        dry_run=True,
    )

    # Connect to exchanges
    try:
        await coinbase.connect()
    except Exception as e:
        logger.warning("Coinbase connection failed (continuing without): %s", e)
        coinbase = None

    try:
        await hyperliquid.connect()
    except Exception as e:
        logger.warning("Hyperliquid connection failed (continuing without): %s", e)
        hyperliquid = None

    # --- Initialize modules ---
    position_tracker = PositionTracker(config, coinbase=coinbase, hyperliquid=hyperliquid)
    funding_monitor = FundingMonitor(config, hyperliquid=hyperliquid)
    hedge_manager = HedgeManager(config, coinbase=coinbase, hyperliquid=hyperliquid)
    allocation_manager = AllocationManager(config)
    risk_manager = RiskManager(config, hyperliquid=hyperliquid, position_tracker=position_tracker)
    rebalancer = Rebalancer(config, allocation_manager=allocation_manager, hedge_manager=hedge_manager)
    alert_manager = AlertManager(config)

    # --- Initialize JLP strategy (if enabled) ---
    drift_client = None
    jlp_tracker = None
    jlp_hedge_manager = None
    jlp_position_tracker = None

    jlp_enabled = config.get("jlp_strategy", {}).get("enabled", False)
    if jlp_enabled:
        jlp_config = config["jlp_strategy"]
        try:
            drift_client = DriftPerpClient(jlp_config, dry_run=True)
            await drift_client.connect()
            logger.info("Drift client connected for JLP hedging")
        except Exception as e:
            logger.warning("Drift connection failed (continuing without JLP): %s", e)
            drift_client = None

        if drift_client:
            try:
                jlp_tracker = JLPTracker(jlp_config, drift_client=drift_client)
                await jlp_tracker.connect()
                jlp_hedge_manager = JLPHedgeManager(jlp_config, jlp_tracker=jlp_tracker, drift_client=drift_client)
                jlp_position_tracker = JLPPositionTracker(config, jlp_hedge_manager=jlp_hedge_manager)
                logger.info("JLP strategy initialized (monitor mode)")
            except Exception as e:
                logger.warning("JLP tracker setup failed: %s", e)
                jlp_tracker = None
                jlp_hedge_manager = None
                jlp_position_tracker = None

    dashboard = Dashboard(
        config,
        position_tracker=position_tracker,
        funding_monitor=funding_monitor,
        risk_manager=risk_manager,
        jlp_position_tracker=jlp_position_tracker,
    )

    # --- Restore state ---
    latest_snapshot = await position_tracker.load_latest_snapshot()
    if latest_snapshot:
        logger.info("Restored snapshot from %s", latest_snapshot.timestamp)

    # --- Start subsystems ---
    await funding_monitor.start()

    # --- Shutdown signal handling ---
    shutdown_event = asyncio.Event()

    def handle_signal():
        logger.info("Shutdown signal received")
        shutdown_event.set()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, handle_signal)
        except NotImplementedError:
            pass  # Windows doesn't support signal handlers in event loop

    # --- Main loop ---
    logger.info("Bot started. Press Ctrl+C to stop.")
    last_snapshot_time = datetime.utcnow()
    cycle_count = 0

    while not shutdown_event.is_set():
        try:
            cycle_count += 1

            # 1. Refresh positions
            snapshot = await position_tracker.refresh()

            # 2. Check funding status (logged by monitor, check signals here)
            tracked_symbols = list(config["portfolio"]["allocations"].keys())
            for symbol in tracked_symbols:
                state = funding_monitor.get_state(symbol)
                if state:
                    if funding_monitor.should_exit(symbol):
                        await alert_manager.send(Alert(
                            severity=AlertSeverity.WARNING,
                            title=f"Funding Exit Signal: {symbol}",
                            message=f"Sustained negative funding for {symbol}. Consider unwinding hedge.",
                            timestamp=datetime.utcnow(),
                        ))

            # 3. Check hedge status
            for symbol in tracked_symbols:
                hedge_status = await hedge_manager.get_status(symbol)
                if hedge_manager.needs_adjustment(hedge_status):
                    await alert_manager.send(Alert(
                        severity=AlertSeverity.WARNING,
                        title=f"Hedge Drift: {symbol}",
                        message=f"Drift {hedge_status.drift_pct:.1%} exceeds threshold. Hedged: {hedge_status.hedged_pct:.1%}, Target: {hedge_manager.target_hedged:.1%}",
                        timestamp=datetime.utcnow(),
                    ))

            # 4. Check risk
            risk_report = await risk_manager.assess()
            if risk_report.level != RiskLevel.OK:
                await alert_manager.send(Alert(
                    severity=AlertSeverity.CRITICAL if risk_report.level == RiskLevel.CRITICAL else AlertSeverity.WARNING,
                    title="Risk Alert",
                    message=f"Level: {risk_report.level.value}. Warnings: {'; '.join(risk_report.warnings)}",
                    timestamp=datetime.utcnow(),
                ))

            # 4b. JLP hedge status and risk
            if jlp_hedge_manager and jlp_position_tracker:
                try:
                    jlp_snapshot = await jlp_position_tracker.refresh()

                    # Check hedge drift
                    jlp_status = await jlp_hedge_manager.get_status()
                    if jlp_hedge_manager.needs_adjustment(jlp_status):
                        adjustments = await jlp_hedge_manager.calculate_adjustments(jlp_status)
                        adj_details = "; ".join(
                            f"{a['asset']}: {a['direction']} ${a['notional_usd']:,.2f}"
                            for a in adjustments
                        )
                        await alert_manager.send(Alert(
                            severity=AlertSeverity.WARNING,
                            title="JLP Hedge Drift",
                            message=f"Net delta: ${jlp_status.total_net_delta:,.2f}. Adjustments needed: {adj_details}",
                            timestamp=datetime.utcnow(),
                        ))

                    # JLP-specific risk checks
                    jlp_warnings = await risk_manager.assess_jlp(jlp_position_tracker)
                    for warning in jlp_warnings:
                        severity = AlertSeverity.CRITICAL if "CRITICAL" in warning else AlertSeverity.WARNING
                        await alert_manager.send(Alert(
                            severity=severity,
                            title="JLP Risk Alert",
                            message=warning,
                            timestamp=datetime.utcnow(),
                        ))

                    # Save JLP snapshot alongside portfolio snapshot
                    if (datetime.utcnow() - last_snapshot_time).total_seconds() >= SNAPSHOT_SAVE_INTERVAL:
                        await jlp_position_tracker.save_snapshot(jlp_snapshot)

                except Exception as e:
                    logger.error("JLP cycle error: %s", e, exc_info=True)

            # 5. Save periodic snapshots
            now = datetime.utcnow()
            if (now - last_snapshot_time).total_seconds() >= SNAPSHOT_SAVE_INTERVAL:
                await position_tracker.save_snapshot(snapshot)
                last_snapshot_time = now

            # 6. Print status
            if cycle_count % 5 == 1:  # Print every 5th cycle
                report = await dashboard.generate_report()
                print(report, flush=True)

            # Wait before next cycle
            try:
                await asyncio.wait_for(shutdown_event.wait(), timeout=POSITION_REFRESH_SECONDS)
            except asyncio.TimeoutError:
                pass  # Normal - timeout means continue loop

        except Exception as e:
            logger.error("Main loop error: %s", e, exc_info=True)
            await asyncio.sleep(10)

    # --- Shutdown ---
    logger.info("Shutting down...")
    await funding_monitor.stop()

    # Save final snapshot
    try:
        snapshot = await position_tracker.refresh()
        await position_tracker.save_snapshot(snapshot)
    except Exception as e:
        logger.error("Failed to save final snapshot: %s", e)

    # Disconnect exchanges
    if coinbase:
        await coinbase.disconnect()
    if hyperliquid:
        await hyperliquid.disconnect()
    if jlp_tracker:
        await jlp_tracker.disconnect()
    if drift_client:
        await drift_client.disconnect()

    logger.info("Bot stopped.")


def main() -> None:
    """CLI entry point. Parses arguments and launches the bot."""
    parser = argparse.ArgumentParser(description="Funding Rate Arbitrage Bot")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to settings.yaml",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level",
    )
    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    config = load_config(args.config)
    asyncio.run(run(config))


if __name__ == "__main__":
    main()
