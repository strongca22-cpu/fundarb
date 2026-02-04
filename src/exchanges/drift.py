#!/usr/bin/env python3
"""
Drift Protocol Perpetual Exchange Connector

Purpose:
    Implements the PerpExchange interface for Drift Protocol on Solana
    using the driftpy SDK. Handles perpetual futures positions for
    delta-neutral hedging of JLP exposure.

Author: AI-Generated
Created: 2026-02-04
Modified: 2026-02-04

Dependencies:
    - driftpy
    - solana
    - solders
    - anchorpy

Usage:
    client = DriftPerpClient(config, dry_run=True)
    await client.connect()
    rate = await client.get_funding_rate("SOL-PERP")

Notes:
    - Requires Solana RPC endpoint (Helius recommended)
    - Requires Solana wallet keypair for authenticated operations
    - Trade methods are dry-run by default (log intent, don't execute)
    - Market symbols use Drift format: 'SOL-PERP', 'BTC-PERP', 'ETH-PERP'
"""

# Standard library imports
import logging
from decimal import Decimal
from typing import Optional

# Third-party imports
import base58
from solders.keypair import Keypair
from solana.rpc.async_api import AsyncClient
from anchorpy import Provider, Wallet

from driftpy.drift_client import DriftClient
from driftpy.drift_user import DriftUser
from driftpy.constants.numeric_constants import (
    PRICE_PRECISION,
    FUNDING_RATE_PRECISION,
    BASE_PRECISION,
    QUOTE_PRECISION,
)
from driftpy.types import (
    OrderParams,
    OrderType,
    MarketType,
    PositionDirection,
)

# Local imports
from src.exchanges.base import PerpExchange

logger = logging.getLogger(__name__)

# Map symbol names to Drift market indexes
DEFAULT_MARKET_MAP = {
    "SOL-PERP": 0,
    "BTC-PERP": 1,
    "ETH-PERP": 2,
}


class DriftPerpClient(PerpExchange):
    """Drift Protocol perpetual futures connector via driftpy SDK.

    Responsibilities:
        - Connect to Drift via Solana RPC
        - Read funding rates, oracle prices, and positions
        - Open/close short positions for JLP hedging
        - Report margin and leverage status
    """

    def __init__(self, config: dict, dry_run: bool = True):
        """Initialize Drift client.

        Args:
            config: jlp_strategy config section from settings.yaml.
            dry_run: If True, log trades but don't execute.
        """
        self.dry_run = dry_run
        self._rpc_url = config.get("solana_rpc", "")
        self._wallet_key = config.get("solana_wallet", "")

        # Build market index map from config
        self._market_map = dict(DEFAULT_MARKET_MAP)
        for m in config.get("drift", {}).get("markets", []):
            self._market_map[m["symbol"]] = m["market_index"]

        self._connection: Optional[AsyncClient] = None
        self._drift_client: Optional[DriftClient] = None
        self._drift_user: Optional[DriftUser] = None
        self._keypair: Optional[Keypair] = None

    def _resolve_market_index(self, symbol: str) -> int:
        """Resolve a symbol name to a Drift market index.

        Args:
            symbol: Market symbol (e.g. 'SOL-PERP').

        Returns:
            Market index integer.

        Raises:
            ValueError: If symbol not found in market map.
        """
        idx = self._market_map.get(symbol)
        if idx is None:
            raise ValueError(f"Unknown Drift market: {symbol}. Known: {list(self._market_map.keys())}")
        return idx

    async def connect(self) -> None:
        """Connect to Drift Protocol via Solana RPC."""
        if not self._rpc_url:
            raise ValueError(
                "Solana RPC URL not configured. Set HELIUS_RPC_URL in .env "
                "(sign up free at https://helius.dev)"
            )

        self._connection = AsyncClient(self._rpc_url)

        # Create wallet from private key or use dummy for read-only
        if self._wallet_key:
            try:
                secret_bytes = base58.b58decode(self._wallet_key)
                self._keypair = Keypair.from_bytes(secret_bytes)
            except Exception as e:
                logger.warning("Failed to load Solana keypair, using read-only: %s", e)
                self._keypair = Keypair()
        else:
            self._keypair = Keypair()

        wallet = Wallet(self._keypair)
        provider = Provider(self._connection, wallet)

        # Initialize Drift client with perp market indexes
        perp_indexes = list(self._market_map.values())
        self._drift_client = DriftClient(
            self._connection,
            wallet,
            "mainnet",
            perp_market_indexes=perp_indexes,
            spot_market_indexes=[0],  # USDC
        )

        await self._drift_client.subscribe()

        # Initialize user account for position/margin queries
        try:
            self._drift_user = self._drift_client.get_user()
        except Exception as e:
            logger.warning("Drift user account not found (no deposits yet): %s", e)
            self._drift_user = None

        logger.info(
            "Drift connected (wallet=%s, markets=%s)",
            str(self._keypair.pubkey())[:8] + "...",
            list(self._market_map.keys()),
        )

    async def disconnect(self) -> None:
        """Disconnect from Drift Protocol."""
        if self._drift_client:
            try:
                await self._drift_client.unsubscribe()
            except Exception:
                pass
        if self._connection:
            try:
                await self._connection.close()
            except Exception:
                pass
        logger.info("Drift disconnected")

    async def get_balance(self, asset: str = "USDC") -> Decimal:
        """Get account balance on Drift.

        Args:
            asset: Asset symbol (default USDC).

        Returns:
            Balance as Decimal.
        """
        if not self._drift_user:
            return Decimal("0")

        try:
            collateral = self._drift_user.get_total_collateral()
            return Decimal(str(collateral)) / Decimal(str(QUOTE_PRECISION))
        except Exception as e:
            logger.warning("Failed to get Drift balance: %s", e)
            return Decimal("0")

    async def get_price(self, symbol: str) -> Decimal:
        """Get oracle price for a perp market.

        Uses the AMM's last oracle price from historical data, which is
        reliably available without requiring oracle subscription.

        Args:
            symbol: Market symbol (e.g. 'SOL-PERP').

        Returns:
            Current oracle price as Decimal.
        """
        market_index = self._resolve_market_index(symbol)
        market = self._drift_client.get_perp_market_account(market_index)
        if not market:
            raise ValueError(f"Perp market {symbol} (index {market_index}) not found")

        price = Decimal(str(market.amm.historical_oracle_data.last_oracle_price)) / Decimal(str(PRICE_PRECISION))
        return price

    async def get_funding_rate(self, symbol: str) -> Decimal:
        """Get the current funding rate for a perp market.

        Drift funding settles hourly. The raw rate from the AMM is in
        quote-per-base units. To get the rate as a fraction of notional
        value, we divide by the oracle price.

        Positive = shorts receive funding (longs pay).
        Negative = shorts pay funding (longs receive).

        Args:
            symbol: Market symbol (e.g. 'SOL-PERP').

        Returns:
            Hourly funding rate as a fraction of notional
            (e.g. 0.0001 = 0.01% per hour).
        """
        market_index = self._resolve_market_index(symbol)
        market = self._drift_client.get_perp_market_account(market_index)
        if not market:
            raise ValueError(f"Perp market {symbol} not found")

        raw_rate = Decimal(str(market.amm.last_funding_rate)) / Decimal(str(FUNDING_RATE_PRECISION))
        price = Decimal(str(market.amm.historical_oracle_data.last_oracle_price)) / Decimal(str(PRICE_PRECISION))

        if price == 0:
            return Decimal("0")

        # Convert from quote-per-base to fraction of notional
        rate = raw_rate / price
        return rate

    async def get_position(self, symbol: str) -> dict:
        """Get current perp position for a market.

        Args:
            symbol: Market symbol (e.g. 'SOL-PERP').

        Returns:
            Position dict with keys: size, notional, unrealizedPnl, direction.
        """
        if not self._drift_user:
            return {"size": Decimal("0"), "notional": Decimal("0"), "unrealizedPnl": Decimal("0"), "direction": "none"}

        market_index = self._resolve_market_index(symbol)

        try:
            position = self._drift_user.get_perp_position(market_index)
            if position is None:
                return {"size": Decimal("0"), "notional": Decimal("0"), "unrealizedPnl": Decimal("0"), "direction": "none"}

            base_size = Decimal(str(position.base_asset_amount)) / Decimal(str(BASE_PRECISION))
            quote_entry = Decimal(str(position.quote_entry_amount)) / Decimal(str(QUOTE_PRECISION))

            # Get current price for notional calculation
            try:
                price = await self.get_price(symbol)
                notional = abs(base_size) * price
            except Exception:
                notional = abs(quote_entry)

            direction = "short" if base_size < 0 else ("long" if base_size > 0 else "none")

            return {
                "size": base_size,
                "notional": notional,
                "unrealizedPnl": Decimal("0"),  # Simplified; full PnL requires more calc
                "direction": direction,
            }
        except Exception as e:
            logger.warning("Failed to get Drift %s position: %s", symbol, e)
            return {"size": Decimal("0"), "notional": Decimal("0"), "unrealizedPnl": Decimal("0"), "direction": "none"}

    async def get_margin_ratio(self) -> Decimal:
        """Get account margin ratio.

        Returns:
            Margin ratio as Decimal (e.g. 0.25 = 25%). Returns 1.0 if no positions.
        """
        if not self._drift_user:
            return Decimal("1.0")

        try:
            collateral = self._drift_user.get_total_collateral()
            margin_req = self._drift_user.get_margin_requirement()

            if margin_req == 0:
                return Decimal("1.0")

            ratio = Decimal(str(collateral)) / Decimal(str(margin_req))
            return ratio
        except Exception as e:
            logger.warning("Failed to get Drift margin ratio: %s", e)
            return Decimal("1.0")

    async def get_leverage(self) -> Decimal:
        """Get account leverage.

        Returns:
            Leverage as Decimal (e.g. 2.5 = 2.5x).
        """
        if not self._drift_user:
            return Decimal("0")

        try:
            leverage_raw = self._drift_user.get_leverage()
            return Decimal(str(leverage_raw)) / Decimal("10000")  # Drift returns leverage * 10000
        except Exception as e:
            logger.warning("Failed to get Drift leverage: %s", e)
            return Decimal("0")

    async def open_short(self, symbol: str, notional_usd: Decimal) -> dict:
        """Open a short perpetual position.

        Args:
            symbol: Market symbol (e.g. 'SOL-PERP').
            notional_usd: Notional value in USD to short.

        Returns:
            Order result dict.
        """
        market_index = self._resolve_market_index(symbol)
        price = await self.get_price(symbol)
        base_amount = notional_usd / price

        if self.dry_run:
            logger.info(
                "[DRY RUN] Drift open_short: %s, notional=$%s, size=%s, price=$%s",
                symbol, notional_usd, base_amount, price,
            )
            return {
                "dry_run": True,
                "symbol": symbol,
                "notional_usd": float(notional_usd),
                "size": float(base_amount),
                "price": float(price),
            }

        order_params = OrderParams(
            order_type=OrderType.Market(),
            market_type=MarketType.Perp(),
            direction=PositionDirection.Short(),
            base_asset_amount=int(base_amount * BASE_PRECISION),
            market_index=market_index,
        )

        tx_sig = await self._drift_client.place_perp_order(order_params)
        logger.info("Drift short opened: %s, notional=$%s, tx=%s", symbol, notional_usd, tx_sig)
        return {
            "symbol": symbol,
            "notional_usd": float(notional_usd),
            "size": float(base_amount),
            "tx": str(tx_sig),
        }

    async def close_short(self, symbol: str, quantity: Optional[Decimal] = None) -> dict:
        """Close a short perpetual position.

        Args:
            symbol: Market symbol.
            quantity: Base amount to close. None = close entire position.

        Returns:
            Order result dict.
        """
        market_index = self._resolve_market_index(symbol)
        position = await self.get_position(symbol)

        if position["direction"] == "none":
            logger.info("No Drift position to close for %s", symbol)
            return {"symbol": symbol, "closed": False, "reason": "no position"}

        close_amount = quantity if quantity else abs(position["size"])

        if self.dry_run:
            logger.info(
                "[DRY RUN] Drift close_short: %s, size=%s",
                symbol, close_amount,
            )
            return {"dry_run": True, "symbol": symbol, "size": float(close_amount)}

        order_params = OrderParams(
            order_type=OrderType.Market(),
            market_type=MarketType.Perp(),
            direction=PositionDirection.Long(),
            base_asset_amount=int(close_amount * BASE_PRECISION),
            market_index=market_index,
        )

        tx_sig = await self._drift_client.place_perp_order(order_params)
        logger.info("Drift short closed: %s, size=%s, tx=%s", symbol, close_amount, tx_sig)
        return {"symbol": symbol, "size": float(close_amount), "tx": str(tx_sig)}
