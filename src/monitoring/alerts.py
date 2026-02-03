#!/usr/bin/env python3
"""
Alert Manager

Purpose:
    Sends notifications via configured channels (Telegram, Discord)
    when important events occur: negative funding, hedge drift,
    low margin, rebalancing triggers, daily summaries.

Author: AI-Generated
Created: 2026-02-03
Modified: 2026-02-03

Dependencies:
    - aiohttp (for webhook/API calls)

Notes:
    - Channels are independently enabled/disabled in config
    - Alert deduplication to avoid spam
    - Daily summary sent at configurable time
"""

# Standard library imports
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger(__name__)

# Deduplication cooldown: don't send the same alert title within this window
DEDUP_COOLDOWN_MINUTES = 30


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Alert:
    """An alert to be dispatched."""
    severity: AlertSeverity
    title: str
    message: str
    timestamp: datetime


class AlertManager:
    """Dispatches alerts to configured notification channels.

    Responsibilities:
        - Receive alert triggers from strategy/risk modules
        - Format messages per channel
        - Send via Telegram bot API and/or Discord webhook
        - Deduplicate repeated alerts within a cooldown window
        - Generate and send daily portfolio summaries
    """

    def __init__(self, config: dict):
        """Initialize alert manager.

        Args:
            config: Parsed settings.yaml config dict.
        """
        self.config = config
        alert_config = config.get("monitoring", {}).get("alerts", {})

        # Discord config
        discord_config = alert_config.get("discord", {})
        self.discord_enabled = discord_config.get("enabled", False)
        self.discord_webhook_url = discord_config.get("webhook_url", "")

        # Telegram config
        telegram_config = alert_config.get("telegram", {})
        self.telegram_enabled = telegram_config.get("enabled", False)
        self.telegram_bot_token = telegram_config.get("bot_token", "")
        self.telegram_chat_id = telegram_config.get("chat_id", "")

        # Trigger config
        self.triggers = config.get("monitoring", {}).get("triggers", {})

        # Deduplication cache: {title: last_sent_timestamp}
        self._sent_cache: dict[str, datetime] = {}

    def _is_duplicate(self, alert: Alert) -> bool:
        """Check if an alert was recently sent (deduplication).

        Args:
            alert: The alert to check.

        Returns:
            True if a similar alert was sent within the cooldown window.
        """
        last_sent = self._sent_cache.get(alert.title)
        if last_sent is None:
            return False
        return (alert.timestamp - last_sent) < timedelta(minutes=DEDUP_COOLDOWN_MINUTES)

    def _format_discord_payload(self, alert: Alert) -> dict:
        """Format an alert as a Discord webhook payload.

        Args:
            alert: The alert to format.

        Returns:
            Discord webhook JSON payload.
        """
        color_map = {
            AlertSeverity.INFO: 3447003,       # Blue
            AlertSeverity.WARNING: 16776960,   # Yellow
            AlertSeverity.CRITICAL: 15158332,  # Red
        }

        return {
            "embeds": [{
                "title": f"[{alert.severity.value.upper()}] {alert.title}",
                "description": alert.message,
                "color": color_map.get(alert.severity, 3447003),
                "timestamp": alert.timestamp.isoformat(),
                "footer": {"text": "FundArb Bot"},
            }]
        }

    async def send(self, alert: Alert) -> None:
        """Dispatch an alert to all enabled channels.

        Args:
            alert: The Alert to send.
        """
        # Dedup check
        if self._is_duplicate(alert):
            logger.debug("Suppressed duplicate alert: %s", alert.title)
            return

        self._sent_cache[alert.title] = alert.timestamp

        # Always log
        log_level = {
            AlertSeverity.INFO: logging.INFO,
            AlertSeverity.WARNING: logging.WARNING,
            AlertSeverity.CRITICAL: logging.ERROR,
        }.get(alert.severity, logging.INFO)

        logger.log(log_level, "[ALERT] %s: %s", alert.title, alert.message)

        # Send to Discord
        if self.discord_enabled and self.discord_webhook_url:
            await self._send_discord(alert)

        # Send to Telegram
        if self.telegram_enabled and self.telegram_bot_token:
            await self._send_telegram(alert)

    async def _send_discord(self, alert: Alert) -> None:
        """Send alert to Discord via webhook.

        Args:
            alert: The alert to send.
        """
        try:
            import aiohttp
            payload = self._format_discord_payload(alert)
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.discord_webhook_url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status >= 400:
                        logger.error("Discord webhook failed: %d", resp.status)
                    else:
                        logger.debug("Discord alert sent: %s", alert.title)
        except ImportError:
            logger.warning("aiohttp not installed, skipping Discord alert")
        except Exception as e:
            logger.error("Failed to send Discord alert: %s", e)

    async def _send_telegram(self, alert: Alert) -> None:
        """Send alert to Telegram via Bot API.

        Args:
            alert: The alert to send.
        """
        try:
            import aiohttp
            text = (
                f"[{alert.severity.value.upper()}] *{alert.title}*\n"
                f"{alert.message}\n"
                f"_{alert.timestamp.strftime('%Y-%m-%d %H:%M UTC')}_"
            )
            url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage"
            payload = {
                "chat_id": self.telegram_chat_id,
                "text": text,
                "parse_mode": "Markdown",
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status >= 400:
                        logger.error("Telegram send failed: %d", resp.status)
                    else:
                        logger.debug("Telegram alert sent: %s", alert.title)
        except ImportError:
            logger.warning("aiohttp not installed, skipping Telegram alert")
        except Exception as e:
            logger.error("Failed to send Telegram alert: %s", e)

    async def send_daily_summary(self, portfolio_data: dict) -> None:
        """Generate and send a daily portfolio summary.

        Args:
            portfolio_data: Current portfolio state for the summary.
        """
        total_value = portfolio_data.get("total_value_usd", "N/A")
        total_funding = portfolio_data.get("total_funding_earned", "N/A")
        margin_ratio = portfolio_data.get("margin_ratio", "N/A")

        positions_text = ""
        for sym, pos in portfolio_data.get("positions", {}).items():
            positions_text += (
                f"  {sym}: spot=${pos.get('spot_value_usd', 0)}, "
                f"perp=${pos.get('perp_notional_usd', 0)}, "
                f"delta=${pos.get('net_delta_usd', 0)}\n"
            )

        message = (
            f"Portfolio Value: ${total_value}\n"
            f"Total Funding Earned: ${total_funding}\n"
            f"Margin Ratio: {margin_ratio}\n"
            f"\nPositions:\n{positions_text}"
        )

        alert = Alert(
            severity=AlertSeverity.INFO,
            title="Daily Portfolio Summary",
            message=message,
            timestamp=datetime.utcnow(),
        )

        # Bypass dedup for daily summaries
        self._sent_cache.pop("Daily Portfolio Summary", None)
        await self.send(alert)
