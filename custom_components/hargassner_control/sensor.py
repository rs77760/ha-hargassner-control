"""
Sensor entities for the Hargassner Control integration.

IMPORTANT: This integration is CONTROL ONLY.
Live boiler telemetry (temperatures, O2, pumps, buffer) is provided by the
BauerGroup IP-HargassnerIntegration
(https://github.com/bauer-group/IP-HargassnerIntegration).

Only status sensors are exposed here:
  - last_sync    Timestamp of the last successful coordinator poll
  - connection   Online / Offline connectivity status
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.entity import EntityCategory
from .diagnostic_data import safe_inventory, discover_values, CloudValueSensor

from .const import DOMAIN
from .coordinator import HargassnerCoordinator
from .number import _device_info

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: Any, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Hargassner Control sensor entities."""
    coordinator: HargassnerCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            HargassnerLastSyncSensor(coordinator),
            HargassnerConnectionSensor(coordinator),
            HargassnerDiagnosticSensor(coordinator, 'last_attempt', 'Dernière tentative', SensorDeviceClass.TIMESTAMP),
            HargassnerDiagnosticSensor(coordinator, 'poll_duration_ms', 'Durée de synchronisation cloud', unit='ms'),
            HargassnerDiagnosticSensor(coordinator, 'consecutive_errors', 'Erreurs consécutives'),
            HargassnerDiagnosticSensor(coordinator, 'total_errors', 'Erreurs depuis le démarrage'),
            HargassnerDiagnosticSensor(coordinator, 'last_error', 'Dernière erreur cloud'),
            HargassnerInventorySensor(coordinator),
            *[CloudValueSensor(coordinator, *item) for item in discover_values(coordinator.data)],
        ]
    )


class HargassnerLastSyncSensor(CoordinatorEntity[HargassnerCoordinator], SensorEntity):
    """Timestamp of the last successful coordinator poll."""

    _attr_has_entity_name = True
    _attr_translation_key = "last_sync"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: HargassnerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_last_sync"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.last_success

    @property
    def available(self) -> bool:
        return True


class HargassnerConnectionSensor(CoordinatorEntity[HargassnerCoordinator], SensorEntity):
    """Online / Offline connectivity status."""

    _attr_has_entity_name = True
    _attr_translation_key = "connection"

    @property
    def available(self) -> bool:
        return True

    def __init__(self, coordinator: HargassnerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_connection"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self) -> str:
        if not self.coordinator.last_update_success:
            return "offline"
        data = self.coordinator.data
        if data is not None and not data.online:
            return "offline"
        return "online"

    @property
    def icon(self) -> str:
        return "mdi:lan-connect" if self.native_value == "online" else "mdi:lan-disconnect"


class HargassnerDiagnosticSensor(CoordinatorEntity[HargassnerCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key, name, device_class=None, unit=None):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        self._attr_unique_id = f'{coordinator.config_entry.entry_id}_cloud_{key}'
        self._attr_device_info = _device_info(coordinator)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        return getattr(self.coordinator, self.key)


class HargassnerInventorySensor(HargassnerDiagnosticSensor):
    def __init__(self, coordinator):
        super().__init__(coordinator, 'inventory', 'Données reçues du cloud')

    @property
    def native_value(self):
        return len(self.coordinator.data.widgets) if self.coordinator.data else 0

    @property
    def extra_state_attributes(self):
        return safe_inventory(self.coordinator.data)
