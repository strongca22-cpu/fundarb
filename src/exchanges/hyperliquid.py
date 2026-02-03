#!/usr/bin/env python3
"""
Hyperliquid Perpetual Exchange Connector

Purpose:
    Implements the PerpExchange interface for Hyperliquid using CCXT
    as the primary connector layer. Handles short perpetual positions
    for the hedged leg and funding rate data collection.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - ccxt (unified exchange connector)

Usage:
    client = HyperliquidClient(wallet_address='0x...', private_key='0x...')
    await client.connect()
    rate = await client.get_funding_rate("BTC")

Notes:
    - Funding payments settle every 8 hours on Hyperliquid
    - CCXT symbol format for HL perps: 'BTC/USDC:USDC'
    - Supports testnet for paper trading
    - Trade methods are dry-run by default (log intent, don't execute)
    - For Hyperliquid, CCXT uses privateKey and walletAddress (not apiKey/secret)
"""

# Standard library imports
import logging
import time
from decimal import Decimal
from typing import Optional

# Third-party imports
import ccxt.async_support as ccxt_async

# Local imports
from src.exchanges.base import PerpExchange

logger = logging.getLogger(__name__)

# Hyperliquid funding interval
FUNDING_INTERVAL_HOURS = 8
FUNDING_PERIODS_PER_DAY = 3


def _to_ccxt_symbol(symbol: str) -> str:
    """Convert a bare symbol like 'BTC' to CCXT perp format 'BTC/USDC:USDC'.

    If the symbol already contains '/', it's returned as-is.

    Args:
        symbol: Bare symbol ('BTC') or full CCXT symbol ('BTC/USDC:USDC').

    Returns:
        CCXT-formatted perpetual symbol.
    """
    if "/" in symbol:
        return symbol
    return f"{symbol}/USDC:USDC"


class HyperliquidClient(PerpExchange):
    """Hyperliquid DEX connector for perpetual futures operations via CCXT."""

    def __init__(
        self,
        private_key: str = "",
        wallet_address: str = "",
        testnet: bool = False,
        dry_run: bool = True,
        # Legacy params for config compat -- mapped internally
        api_key: str = "",
        api_secret: str = "",
    ):
        """Initialize Hyperliquid client.

        Args:
            private_key: Ethereum private key for signing (or pass via api_secret).
            wallet_address: Ethereum wallet address (or pass via api_key).
            testnet: If True, use testnet environment.
            dry_run: If True, log trades but don't execute.
            api_key: Legacy alias for wallet_address (from config).
            api_secret: Legacy alias for private_key (from config).
        """
        # Support both naming conventions from config
        self.private_key = private_key or api_secret
        self.wallet_address = wallet_address or api_key
        self.testnet = testnet
        self.dry_run = dry_run
        self._exchange: Optional[ccxt_async.hyperliquid] = None

    async def connect(self) -> None:
        """Establish connection and authenticate with Hyperliquid via CCXT."""
        config = {
            "enableRateLimit": True,
        }

        # Only set credentials if provided (allows read-only mode)
        if self.private_key:
            config["privateKey"] = self.private_key
        if self.wallet_address:
            config["walletAddress"] = self.wallet_address

        self._exchange = ccxt_async.hyperliquid(config)

        if self.testnet:
            self._exchange.set_sandbox_mode(True)

        # Load markets to populate symbol data
        await self._exchange.load_markets()
        logger.info(
            "Hyperliquid connected (testnet=%s, markets=%d)",
            self.testnet,
            len(self._exchange.markets),
        )

    async def disconnect(self) -> None:
        """Gracefully close the Hyperliquid connection."""
        if self._exchange:
            await self._exchange.close()
            self._exchange = None
            logger.info("Hyperliquid disconnected")

    async def get_balance(self, asset: str) -> Decimal:
        """Return available balance for a given asset.

        Args:
            asset: Ticker symbol (e.g. 'USDC').

        Returns:
            Total balance as Decimal.
        """
        balance = await self._exchange.fetch_balance()
        total = balance.get(asset, {}).get("total", 0)
        return Decimal(str(total)) if total else Decimal("0")

    async def get_price(self, symbol: str) -> Decimal:
        """Return the current mid-price for a perpetual symbol.

        Args:
            symbol: Bare ('BTC') or CCXT ('BTC/USDC:USDC') symbol.

        Returns:
            Current last price as Decimal.
        """
        ccxt_sym = _to_ccxt_symbol(symbol)
        ticker = await self._exchange.fetch_ticker(ccxt_sym)
        return Decimal(str(ticker["last"]))

    async def get_funding_rate(self, symbol: str) -> Decimal:
        """Return the current funding rate for a perpetual symbol.

        Args:
            symbol: Bare ('BTC') or CCXT ('BTC/USDC:USDC') symbol.

        Returns:
            Current funding rate as Decimal (e.g. 0.0001 = 0.01%).
        """
        ccxt_sym = _to_ccxt_symbol(symbol)
        funding = await self._exchange.fetch_funding_rate(ccxt_sym)
        rate = funding.get("fundingRate", 0)
        return Decimal(str(rate)) if rate is not None else Decimal("0")

    async def get_funding_history(self, symbol: str, days: int = 30) -> list[dict]:
        """Fetch historical funding rate data.

        Args:
            symbol: Bare ('BTC') or CCXT ('BTC/USDC:USDC') symbol.
            days: Number of days of history to fetch.

        Returns:
            List of funding rate records with keys:
                timestamp, fundingRate, fundingTimestamp, symbol
        """
        ccxt_sym = _to_ccxt_symbol(symbol)
        since_ms = int((time.time() - days * 86400) * 1000)

        all_records = []
        current_since = since_ms

        while True:
            records = await self._exchange.fetch_funding_rate_history(
                ccxt_sym, since=current_since, limit=500
            )
            if not records:
                break
            all_records.extend(records)
            # Move past the last record's timestamp
            current_since = records[-1]["timestamp"] + 1
            # If we got fewer than limit, we've reached the end
            if len(records) < 500:
                break

        logger.info(
            "Fetched %d funding rate records for %s (%d days)",
            len(all_records), symbol, days,
        )
        return all_records

    async def get_position(self, symbol: str) -> dict:
        """Return current position details for a perpetual symbol.

        Args:
            symbol: Bare ('BTC') or CCXT ('BTC/USDC:USDC') symbol.

        Returns:
            Position dict with keys:
                symbol, side, size, notional, entryPrice, unrealizedPnl
            Returns empty position dict if no position.
        """
        ccxt_sym = _to_ccxt_symbol(symbol)
        positions = await self._exchange.fetch_positions([ccxt_sym])

        if not positions:
            return {
                "symbol": symbol,
                "side": "none",
                "size": Decimal("0"),
                "notional": Decimal("0"),
                "entryPrice": Decimal("0"),
                "unrealizedPnl": Decimal("0"),
            }

        pos = positions[0]
        contracts = Decimal(str(pos.get("contracts", 0) or 0))
        notional = Decimal(str(pos.get("notional", 0) or 0))
        entry_price = Decimal(str(pos.get("entryPrice", 0) or 0))
        unrealized_pnl = Decimal(str(pos.get("unrealizedPnl", 0) or 0))
        side = pos.get("side", "none") or "none"

        return {
            "symbol": symbol,
            "side": side,
            "size": contracts,
            "notional": notional,
            "entryPrice": entry_price,
            "unrealizedPnl": unrealized_pnl,
        }

    async def get_margin_ratio(self) -> Decimal:
        """Return the account margin ratio.

        Returns:
            Margin ratio as Decimal (e.g. 0.25 = 25%).
            Returns 1.0 if no positions (fully margined).
        """
        balance = await self._exchange.fetch_balance()
        info = balance.get("info", {})

        # CCXT structures Hyperliquid balance info with marginSummary
        margin_summary = info.get("marginSummary", {})
        if margin_summary:
            account_value = Decimal(str(margin_summary.get("accountValue", "0")))
            total_margin_used = Decimal(str(margin_summary.get("totalMarginUsed", "0")))
            if total_margin_used > 0:
                return (account_value - total_margin_used) / account_value
            return Decimal("1")

        # Fallback: try crossMarginSummary
        cross_margin = info.get("crossMarginSummary", {})
        if cross_margin:
            account_value = Decimal(str(cross_margin.get("accountValue", "0")))
            total_margin = Decimal(str(cross_margin.get("totalMarginUsed", "0")))
            if total_margin > 0:
                return (account_value - total_margin) / account_value

        return Decimal("1")

    async def open_short(self, symbol: str, notional_usd: Decimal) -> dict:
        """Open a short perpetual position (or log intent in dry-run).

        Args:
            symbol: Bare ('BTC') or CCXT ('BTC/USDC:USDC') symbol.
            notional_usd: Notional value in USD.

        Returns:
            Order result dict.
        """
        ccxt_sym = _to_ccxt_symbol(symbol)
        price = await self.get_price(symbol)
        size = notional_usd / price

        if self.dry_run:
            result = {
                "dry_run": True,
                "side": "sell",
                "symbol": ccxt_sym,
                "notional_usd": str(notional_usd),
                "estimated_size": str(size),
                "price": str(price),
            }
            logger.info(
                "[DRY RUN] SHORT %s: $%s notional (~%s @ %s)",
                symbol, notional_usd, size, price,
            )
            return result

        order = await self._exchange.create_market_sell_order(
            ccxt_sym, float(size)
        )
        logger.info(
            "SHORT %s: %s filled @ %s",
            symbol, order.get("filled"), order.get("average"),
        )
        return order

    async def close_short(self, symbol: str, quantity: Optional[Decimal] = None) -> dict:
        """Close an existing short perpetual position (or log intent in dry-run).

        Args:
            symbol: Bare ('BTC') or CCXT ('BTC/USDC:USDC') symbol.
            quantity: Amount to close; None = close entire position.

        Returns:
            Order result dict.
        """
        ccxt_sym = _to_ccxt_symbol(symbol)

        if quantity is None:
            position = await self.get_position(symbol)
            quantity = abs(position["size"])
            if quantity == 0:
                logger.warning("No position to close for %s", symbol)
                return {"symbol": symbol, "status": "no_position"}

        if self.dry_run:
            price = await self.get_price(symbol)
            result = {
                "dry_run": True,
                "side": "buy",
                "symbol": ccxt_sym,
                "quantity": str(quantity),
                "estimated_usd": str(quantity * price),
                "price": str(price),
            }
            logger.info(
                "[DRY RUN] CLOSE SHORT %s: %s (~$%s)",
                symbol, quantity, quantity * price,
            )
            return result

        order = await self._exchange.create_market_buy_order(
            ccxt_sym, float(quantity)
        )
        logger.info(
            "CLOSE SHORT %s: %s filled @ %s",
            symbol, order.get("filled"), order.get("average"),
        )
        return order
