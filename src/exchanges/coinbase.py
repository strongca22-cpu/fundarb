#!/usr/bin/env python3
"""
Coinbase Spot Exchange Connector

Purpose:
    Implements the SpotExchange interface for Coinbase using CCXT
    as the primary connector layer. Handles spot buying/selling for
    the hedged and unhedged legs of each asset position.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - ccxt (unified exchange connector)

Usage:
    client = CoinbaseClient(api_key, api_secret)
    await client.connect()
    price = await client.get_price("BTC/USD")

Notes:
    - API credentials should be provided via environment variables
    - Supports sandbox mode for testing
    - Trade methods are dry-run by default (log intent, don't execute)
    - Symbol format: CCXT standard e.g. 'BTC/USD', 'ETH/USD'
"""

# Standard library imports
import logging
from decimal import Decimal
from typing import Optional

# Third-party imports
import ccxt.async_support as ccxt_async

# Local imports
from src.exchanges.base import SpotExchange

logger = logging.getLogger(__name__)


class CoinbaseClient(SpotExchange):
    """Coinbase Advanced Trade API connector for spot operations via CCXT."""

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        sandbox: bool = False,
        dry_run: bool = True,
    ):
        """Initialize Coinbase client.

        Args:
            api_key: Coinbase API key.
            api_secret: Coinbase API secret.
            sandbox: If True, use sandbox environment.
            dry_run: If True, log trades but don't execute.
        """
        self.api_key = api_key
        self.api_secret = api_secret
        self.sandbox = sandbox
        self.dry_run = dry_run
        self._exchange: Optional[ccxt_async.coinbase] = None

    async def connect(self) -> None:
        """Establish connection and authenticate with Coinbase via CCXT."""
        config = {
            "apiKey": self.api_key,
            "secret": self.api_secret,
            "enableRateLimit": True,
        }
        if self.sandbox:
            config["sandbox"] = True

        self._exchange = ccxt_async.coinbase(config)

        # Load markets to populate symbol data
        await self._exchange.load_markets()
        logger.info(
            "Coinbase connected (sandbox=%s, markets=%d)",
            self.sandbox,
            len(self._exchange.markets),
        )

    async def disconnect(self) -> None:
        """Gracefully close the Coinbase connection."""
        if self._exchange:
            await self._exchange.close()
            self._exchange = None
            logger.info("Coinbase disconnected")

    async def get_balance(self, asset: str) -> Decimal:
        """Return available balance for a given asset.

        Args:
            asset: Ticker symbol (e.g. 'BTC', 'USDC', 'USD').

        Returns:
            Total balance as Decimal.
        """
        balance = await self._exchange.fetch_balance()
        total = balance.get(asset, {}).get("total", 0)
        return Decimal(str(total)) if total else Decimal("0")

    async def get_price(self, symbol: str) -> Decimal:
        """Return the current mid-price for a symbol.

        Args:
            symbol: CCXT trading pair (e.g. 'BTC/USD').

        Returns:
            Current last price as Decimal.
        """
        ticker = await self._exchange.fetch_ticker(symbol)
        return Decimal(str(ticker["last"]))

    async def buy(self, symbol: str, amount_usd: Decimal) -> dict:
        """Place a market buy order (or log intent in dry-run).

        Args:
            symbol: CCXT trading pair (e.g. 'BTC/USD').
            amount_usd: USD amount to spend.

        Returns:
            Order result dict.
        """
        price = await self.get_price(symbol)
        quantity = amount_usd / price

        if self.dry_run:
            result = {
                "dry_run": True,
                "side": "buy",
                "symbol": symbol,
                "amount_usd": str(amount_usd),
                "estimated_qty": str(quantity),
                "price": str(price),
            }
            logger.info(
                "[DRY RUN] BUY %s: $%s (~%s @ %s)",
                symbol, amount_usd, quantity, price,
            )
            return result

        order = await self._exchange.create_market_buy_order(
            symbol, float(quantity)
        )
        logger.info(
            "BUY %s: %s filled @ %s",
            symbol, order.get("filled"), order.get("average"),
        )
        return order

    async def sell(self, symbol: str, quantity: Decimal) -> dict:
        """Place a market sell order (or log intent in dry-run).

        Args:
            symbol: CCXT trading pair (e.g. 'BTC/USD').
            quantity: Amount of asset to sell.

        Returns:
            Order result dict.
        """
        if self.dry_run:
            price = await self.get_price(symbol)
            result = {
                "dry_run": True,
                "side": "sell",
                "symbol": symbol,
                "quantity": str(quantity),
                "estimated_usd": str(quantity * price),
                "price": str(price),
            }
            logger.info(
                "[DRY RUN] SELL %s: %s (~$%s)",
                symbol, quantity, quantity * price,
            )
            return result

        order = await self._exchange.create_market_sell_order(
            symbol, float(quantity)
        )
        logger.info(
            "SELL %s: %s filled @ %s",
            symbol, order.get("filled"), order.get("average"),
        )
        return order
