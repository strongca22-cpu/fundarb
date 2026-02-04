#!/usr/bin/env python3
"""
Position Tracker

Purpose:
    Maintains a unified view of all positions across exchanges.
    Aggregates spot (Coinbase) and perp (Hyperliquid) positions
    into a single portfolio state with per-asset breakdowns.
    Also tracks JLP + Drift hedge positions via JLPPositionTracker.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-04

Dependencies:
    - asyncio
    - json (for snapshot persistence)

Notes:
    - Persists snapshots to data/positions/ for recovery
    - Tracks both hedged and unhedged components per asset
    - Calculates net delta and PnL per asset and total
    - JLPPositionTracker polls JLP balance and Drift shorts

Data Sources:
    - Coinbase: spot balances
    - Hyperliquid: perp positions, margin, funding accrued
    - Jupiter/Solana RPC: JLP token balance
    - Drift: perp positions, margin, leverage
    - Output: data/positions/
"""

# Standard library imports
import json
import logging
from decimal import Decimal
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class AssetPosition:
    """Consolidated position for a single asset."""
    symbol: str
    # Spot side (Coinbase)
    spot_quantity: Decimal = Decimal("0")
    spot_value_usd: Decimal = Decimal("0")
    # Perp side (Hyperliquid)
    perp_size: Decimal = Decimal("0")            # Negative = short
    perp_notional_usd: Decimal = Decimal("0")
    perp_unrealized_pnl: Decimal = Decimal("0")
    # Funding
    total_funding_earned: Decimal = Decimal("0")
    # Derived
    net_delta_usd: Decimal = Decimal("0")
    total_value_usd: Decimal = Decimal("0")


@dataclass
class PortfolioSnapshot:
    """Point-in-time snapshot of the full portfolio."""
    timestamp: datetime
    positions: dict[str, AssetPosition] = field(default_factory=dict)
    total_value_usd: Decimal = Decimal("0")
    total_funding_earned: Decimal = Decimal("0")
    hyperliquid_margin_usd: Decimal = Decimal("0")


def _decimal_serializer(obj):
    """JSON serializer for Decimal and datetime objects."""
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _snapshot_to_dict(snapshot: PortfolioSnapshot) -> dict:
    """Convert a PortfolioSnapshot to a JSON-serializable dict."""
    return {
        "timestamp": snapshot.timestamp.isoformat(),
        "positions": {
            sym: {
                "symbol": pos.symbol,
                "spot_quantity": str(pos.spot_quantity),
                "spot_value_usd": str(pos.spot_value_usd),
                "perp_size": str(pos.perp_size),
                "perp_notional_usd": str(pos.perp_notional_usd),
                "perp_unrealized_pnl": str(pos.perp_unrealized_pnl),
                "total_funding_earned": str(pos.total_funding_earned),
                "net_delta_usd": str(pos.net_delta_usd),
                "total_value_usd": str(pos.total_value_usd),
            }
            for sym, pos in snapshot.positions.items()
        },
        "total_value_usd": str(snapshot.total_value_usd),
        "total_funding_earned": str(snapshot.total_funding_earned),
        "hyperliquid_margin_usd": str(snapshot.hyperliquid_margin_usd),
    }


def _dict_to_snapshot(data: dict) -> PortfolioSnapshot:
    """Reconstruct a PortfolioSnapshot from a dict (loaded from JSON)."""
    positions = {}
    for sym, pos_data in data.get("positions", {}).items():
        positions[sym] = AssetPosition(
            symbol=pos_data["symbol"],
            spot_quantity=Decimal(pos_data["spot_quantity"]),
            spot_value_usd=Decimal(pos_data["spot_value_usd"]),
            perp_size=Decimal(pos_data["perp_size"]),
            perp_notional_usd=Decimal(pos_data["perp_notional_usd"]),
            perp_unrealized_pnl=Decimal(pos_data["perp_unrealized_pnl"]),
            total_funding_earned=Decimal(pos_data["total_funding_earned"]),
            net_delta_usd=Decimal(pos_data["net_delta_usd"]),
            total_value_usd=Decimal(pos_data["total_value_usd"]),
        )
    return PortfolioSnapshot(
        timestamp=datetime.fromisoformat(data["timestamp"]),
        positions=positions,
        total_value_usd=Decimal(data["total_value_usd"]),
        total_funding_earned=Decimal(data["total_funding_earned"]),
        hyperliquid_margin_usd=Decimal(data["hyperliquid_margin_usd"]),
    )


class PositionTracker:
    """Tracks and persists portfolio positions across exchanges.

    Responsibilities:
        - Poll exchanges for current positions
        - Build unified AssetPosition per tracked asset
        - Calculate portfolio-level aggregates
        - Persist periodic snapshots for recovery and reporting
    """

    def __init__(self, config: dict, coinbase=None, hyperliquid=None):
        """Initialize the position tracker.

        Args:
            config: Parsed settings.yaml config dict.
            coinbase: CoinbaseClient instance.
            hyperliquid: HyperliquidClient instance.
        """
        self.config = config
        self.coinbase = coinbase
        self.hyperliquid = hyperliquid
        self.positions: dict[str, AssetPosition] = {}
        self._positions_dir = Path(config.get("data", {}).get("positions_dir", "data/positions"))
        self._positions_dir.mkdir(parents=True, exist_ok=True)

        # Track cumulative funding (persisted between snapshots)
        self._cumulative_funding: dict[str, Decimal] = {}

    async def refresh(self) -> PortfolioSnapshot:
        """Refresh positions from all exchanges and return snapshot.

        Returns:
            Current PortfolioSnapshot.
        """
        now = datetime.utcnow()
        tracked_symbols = list(self.config.get("portfolio", {}).get("allocations", {}).keys())
        positions = {}
        total_value = Decimal("0")
        total_funding = Decimal("0")

        for symbol in tracked_symbols:
            pos = await self._build_asset_position(symbol)
            positions[symbol] = pos
            total_value += pos.total_value_usd
            total_funding += pos.total_funding_earned

        # Get Hyperliquid margin info
        hl_margin = Decimal("0")
        if self.hyperliquid:
            try:
                hl_balance = await self.hyperliquid.get_balance("USDC")
                hl_margin = hl_balance
            except Exception as e:
                logger.warning("Failed to get HL margin: %s", e)

        snapshot = PortfolioSnapshot(
            timestamp=now,
            positions=positions,
            total_value_usd=total_value,
            total_funding_earned=total_funding,
            hyperliquid_margin_usd=hl_margin,
        )

        self.positions = positions
        logger.info(
            "Portfolio refreshed: %d assets, $%s total value",
            len(positions), total_value,
        )
        return snapshot

    async def _build_asset_position(self, symbol: str) -> AssetPosition:
        """Build a consolidated AssetPosition for a single asset.

        Args:
            symbol: Asset symbol (e.g. 'BTC').

        Returns:
            AssetPosition with data from both exchanges.
        """
        spot_qty = Decimal("0")
        spot_value = Decimal("0")
        perp_size = Decimal("0")
        perp_notional = Decimal("0")
        perp_pnl = Decimal("0")

        # Spot side (Coinbase)
        if self.coinbase:
            try:
                spot_qty = await self.coinbase.get_balance(symbol)
                if spot_qty > 0:
                    spot_price = await self.coinbase.get_price(f"{symbol}/USD")
                    spot_value = spot_qty * spot_price
            except Exception as e:
                logger.warning("Failed to get Coinbase %s position: %s", symbol, e)

        # Perp side (Hyperliquid)
        if self.hyperliquid:
            try:
                perp_pos = await self.hyperliquid.get_position(symbol)
                perp_size = perp_pos.get("size", Decimal("0"))
                perp_notional = abs(perp_pos.get("notional", Decimal("0")))
                perp_pnl = perp_pos.get("unrealizedPnl", Decimal("0"))
            except Exception as e:
                logger.warning("Failed to get Hyperliquid %s position: %s", symbol, e)

        # Net delta: spot value + perp (negative if short)
        perp_direction = Decimal("-1") if perp_size < 0 else Decimal("1")
        if perp_size == 0:
            perp_direction = Decimal("0")
        net_delta = spot_value + (perp_notional * perp_direction)

        # Cumulative funding (carry forward from previous snapshots)
        funding = self._cumulative_funding.get(symbol, Decimal("0"))

        # Total value = spot + perp unrealized PnL + funding
        total_value = spot_value + perp_pnl + funding

        return AssetPosition(
            symbol=symbol,
            spot_quantity=spot_qty,
            spot_value_usd=spot_value,
            perp_size=perp_size,
            perp_notional_usd=perp_notional,
            perp_unrealized_pnl=perp_pnl,
            total_funding_earned=funding,
            net_delta_usd=net_delta,
            total_value_usd=total_value,
        )

    async def save_snapshot(self, snapshot: PortfolioSnapshot) -> None:
        """Persist a portfolio snapshot to disk.

        Args:
            snapshot: The snapshot to save.
        """
        filename = f"snapshot_{snapshot.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        filepath = self._positions_dir / filename

        data = _snapshot_to_dict(snapshot)
        filepath.write_text(json.dumps(data, indent=2))
        logger.info("Snapshot saved: %s", filepath)

    async def load_latest_snapshot(self) -> Optional[PortfolioSnapshot]:
        """Load the most recent persisted snapshot.

        Returns:
            Most recent PortfolioSnapshot, or None if none exists.
        """
        snapshots = sorted(self._positions_dir.glob("snapshot_*.json"))
        if not snapshots:
            logger.info("No existing snapshots found")
            return None

        latest = snapshots[-1]
        data = json.loads(latest.read_text())
        snapshot = _dict_to_snapshot(data)
        logger.info("Loaded snapshot from %s", latest.name)

        # Restore cumulative funding from snapshot
        for sym, pos in snapshot.positions.items():
            self._cumulative_funding[sym] = pos.total_funding_earned

        return snapshot


# ---------------------------------------------------------------------------
# JLP Position Tracker
# ---------------------------------------------------------------------------

@dataclass
class JLPSnapshot:
    """Point-in-time snapshot of JLP + Drift hedge position."""

    timestamp: datetime
    jlp_balance: Decimal = Decimal("0")
    jlp_value_usd: Decimal = Decimal("0")
    jlp_price: Decimal = Decimal("0")
    crypto_exposures: dict = field(default_factory=dict)   # {SOL: $val, ...}
    drift_shorts: dict = field(default_factory=dict)       # {SOL: $notional, ...}
    hedge_ratios: dict = field(default_factory=dict)       # {SOL: 0.98, ...}
    net_deltas: dict = field(default_factory=dict)         # {SOL: $50, ...}
    drift_margin_usd: Decimal = Decimal("0")
    drift_leverage: Decimal = Decimal("0")


def _jlp_snapshot_to_dict(snapshot: JLPSnapshot) -> dict:
    """Convert a JLPSnapshot to a JSON-serializable dict."""
    return {
        "timestamp": snapshot.timestamp.isoformat(),
        "jlp_balance": str(snapshot.jlp_balance),
        "jlp_value_usd": str(snapshot.jlp_value_usd),
        "jlp_price": str(snapshot.jlp_price),
        "crypto_exposures": {k: str(v) for k, v in snapshot.crypto_exposures.items()},
        "drift_shorts": {k: str(v) for k, v in snapshot.drift_shorts.items()},
        "hedge_ratios": {k: str(v) for k, v in snapshot.hedge_ratios.items()},
        "net_deltas": {k: str(v) for k, v in snapshot.net_deltas.items()},
        "drift_margin_usd": str(snapshot.drift_margin_usd),
        "drift_leverage": str(snapshot.drift_leverage),
    }


class JLPPositionTracker:
    """Tracks JLP + Drift hedge positions and persists snapshots.

    Responsibilities:
        - Poll JLP balance and Drift positions via JLPHedgeManager
        - Build JLPSnapshot with full hedge breakdown
        - Persist snapshots for recovery and reporting
    """

    def __init__(self, config: dict, jlp_hedge_manager=None):
        """Initialize JLP position tracker.

        Args:
            config: Parsed settings.yaml config dict.
            jlp_hedge_manager: JLPHedgeManager instance.
        """
        self.config = config
        self.jlp_hedge_manager = jlp_hedge_manager
        self.latest_snapshot: Optional[JLPSnapshot] = None
        self._positions_dir = Path(config.get("data", {}).get("positions_dir", "data/positions"))
        self._positions_dir.mkdir(parents=True, exist_ok=True)

    async def refresh(self, jlp_price_override: Optional[Decimal] = None) -> JLPSnapshot:
        """Refresh JLP positions and return snapshot.

        Args:
            jlp_price_override: Optional manual JLP price.

        Returns:
            Current JLPSnapshot.
        """
        now = datetime.utcnow()

        if not self.jlp_hedge_manager:
            self.latest_snapshot = JLPSnapshot(timestamp=now)
            return self.latest_snapshot

        status = await self.jlp_hedge_manager.get_status(jlp_price_override)
        jlp_pos = await self.jlp_hedge_manager.jlp_tracker.get_position(jlp_price_override)

        snapshot = JLPSnapshot(
            timestamp=now,
            jlp_balance=jlp_pos.balance,
            jlp_value_usd=jlp_pos.value_usd,
            jlp_price=jlp_pos.jlp_price,
            crypto_exposures=status.crypto_exposures,
            drift_shorts=status.drift_shorts,
            hedge_ratios=status.hedge_ratios,
            net_deltas=status.net_deltas,
            drift_margin_usd=status.drift_margin_usd,
            drift_leverage=status.drift_leverage,
        )

        self.latest_snapshot = snapshot
        logger.info(
            "JLP snapshot: balance=%s, value=$%s, leverage=%sx",
            snapshot.jlp_balance, snapshot.jlp_value_usd, snapshot.drift_leverage,
        )
        return snapshot

    async def save_snapshot(self, snapshot: JLPSnapshot) -> None:
        """Persist a JLP snapshot to disk.

        Args:
            snapshot: The snapshot to save.
        """
        filename = f"jlp_snapshot_{snapshot.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        filepath = self._positions_dir / filename

        data = _jlp_snapshot_to_dict(snapshot)
        filepath.write_text(json.dumps(data, indent=2))
        logger.info("JLP snapshot saved: %s", filepath)
