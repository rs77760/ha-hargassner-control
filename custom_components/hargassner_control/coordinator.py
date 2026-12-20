"""
DataUpdateCoordinator for the Hargassner Connect integration.

A single GET /widgets call every 15 minutes keeps all entities current.
All entities share this one coordinator — no per-entity polling.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from time import monotonic

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api_client import (
    HargassnerApiClient,
    HargassnerAuthError,
    HargassnerConnectionError,
    HargassnerData,
    HargassnerError,
)
from .const import DOMAIN, SCAN_INTERVAL_MINUTES

_LOGGER = logging.getLogger(__name__)


class HargassnerCoordinator(DataUpdateCoordinator[HargassnerData]):
    """Polls GET /widgets on a fixed schedule and shares the parsed result."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, client: HargassnerApiClient, entry: ConfigEntry) -> None:
        self.interval_seconds = max(30, min(900, int(entry.options.get('poll_interval_seconds', 30))))
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=self.interval_seconds),
        )
        self.client = client
        self.last_attempt = None
        self.last_success = None
        self.poll_duration_ms = None
        self.consecutive_errors = 0
        self.total_errors = 0
        self.last_error = None

    async def set_interval(self, seconds: int) -> None:
        self.interval_seconds = max(30, min(900, int(seconds)))
        self.update_interval = timedelta(seconds=self.interval_seconds)
        entry = self.config_entry
        self.hass.config_entries.async_update_entry(entry, options={**entry.options, 'poll_interval_seconds': self.interval_seconds})
        await self.async_request_refresh()

    async def _async_update_data(self) -> HargassnerData:
        """Fetch fresh data; raise UpdateFailed so entities go unavailable on error."""
        self.last_attempt = datetime.now(timezone.utc)
        started = monotonic()
        try:
            data = await self.client.async_get_data()
        except HargassnerAuthError as exc:
            self._record_failure("Authentification")
            raise UpdateFailed(
                f"Authentication error — check your Hargassner Connect credentials: {exc}"
            ) from exc
        except HargassnerConnectionError as exc:
            self._record_failure("Réseau")
            raise UpdateFailed(f"Cannot reach the Hargassner Connect portal: {exc}") from exc
        except HargassnerError as exc:
            self._record_failure(f"HTTP {getattr(exc, 'status', 'API')}")
            if getattr(exc, 'status', None) == 429:
                self.update_interval = timedelta(seconds=max(300,self.interval_seconds))
            raise UpdateFailed(f"Hargassner API error: {exc}") from exc
        except TimeoutError as exc:
            self._record_failure("Délai dépassé")
            raise UpdateFailed("Hargassner cloud timeout") from exc
        finally:
            self.poll_duration_ms = round((monotonic() - started) * 1000)

        self.last_success = datetime.now(timezone.utc)
        self.consecutive_errors = 0
        self.update_interval = timedelta(seconds=self.interval_seconds)

        _LOGGER.debug(
            "Poll OK — %d widget(s), online=%s, pellets=%s kg",
            len(data.widgets),
            data.online,
            data.value("HEATER", "fuel_stock"),
        )
        return data

    def _record_failure(self, reason: str) -> None:
        self.consecutive_errors += 1
        self.total_errors += 1
        self.last_error = reason
