#!/usr/bin/env python3
"""
Abstract Exchange Base Class

Purpose:
    Defines the interface that all exchange connectors must implement.
    Provides common functionality (rate limiting, error handling, logging).

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - abc (standard library)
"""

# Standard library imports
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Optional

# Constants
DEFAULT_TIMEOUT_SECONDS = 30


class ExchangeBase(ABC):
    """Abstract base class for exchange connectors."""

    @abstractmethod
    async def connect(self) -> None:
        """Establish connection and authenticate with the exchange."""
        ...

    @abstractmethod
    async def disconnect(self) -> None:
        """Gracefully close the exchange connection."""
        ...

    @abstractmethod
    async def get_balance(self, asset: str) -> Decimal:
        """Return available balance for a given asset.

        Args:
            asset: Ticker symbol (e.g. 'BTC', 'USDC').

        Returns:
            Available balance as Decimal.
        """
        ...

    @abstractmethod
    async def get_price(self, symbol: str) -> Decimal:
        """Return the current mid-price for a symbol.

        Args:
            symbol: Trading pair (e.g. 'BTC-USD').

        Returns:
            Current price as Decimal.
        """
        ...


class SpotExchange(ExchangeBase):
    """Base class for spot exchanges (e.g. Coinbase)."""

    @abstractmethod
    async def buy(self, symbol: str, amount_usd: Decimal) -> dict:
        """Place a market buy order.

        Args:
            symbol: Trading pair.
            amount_usd: USD amount to spend.

        Returns:
            Order result dict.
        """
        ...

    @abstractmethod
    async def sell(self, symbol: str, quantity: Decimal) -> dict:
        """Place a market sell order.

        Args:
            symbol: Trading pair.
            quantity: Amount of asset to sell.

        Returns:
            Order result dict.
        """
        ...


class PerpExchange(ExchangeBase):
    """Base class for perpetual futures exchanges (e.g. Hyperliquid)."""

    @abstractmethod
    async def open_short(self, symbol: str, notional_usd: Decimal) -> dict:
        """Open a short perpetual position.

        Args:
            symbol: Perp symbol (e.g. 'BTC').
            notional_usd: Notional value in USD.

        Returns:
            Order result dict.
        """
        ...

    @abstractmethod
    async def close_short(self, symbol: str, quantity: Optional[Decimal] = None) -> dict:
        """Close an existing short perpetual position.

        Args:
            symbol: Perp symbol.
            quantity: Amount to close; None = close entire position.

        Returns:
            Order result dict.
        """
        ...

    @abstractmethod
    async def get_funding_rate(self, symbol: str) -> Decimal:
        """Return the current funding rate for a symbol.

        Args:
            symbol: Perp symbol.

        Returns:
            Current funding rate as Decimal (e.g. 0.0001 = 0.01%).
        """
        ...

    @abstractmethod
    async def get_position(self, symbol: str) -> dict:
        """Return current position details for a symbol.

        Args:
            symbol: Perp symbol.

        Returns:
            Position dict with size, entry price, unrealized PnL, etc.
        """
        ...

    @abstractmethod
    async def get_margin_ratio(self) -> Decimal:
        """Return the account margin ratio.

        Returns:
            Margin ratio as Decimal (e.g. 0.25 = 25%).
        """
        ...
