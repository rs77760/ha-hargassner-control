"""Read-only inspection of the data returned by the existing cloud poll."""
from __future__ import annotations

import re

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .number import _device_info


SENSITIVE = re.compile(r'password|token|secret|email|address|serial|resource|account|user|phone|url|location|name|(^|_)id($|_)', re.I)
OPERATIONAL = re.compile(r'temp|fuel|pellet|stock|state|status|mode|power|energy|consum|runtime|hours|count|error|warning|alarm|pressure|flow|pump|level|percent|firmware|version|online|target|ignition|burn|oxygen|fan|efficiency|capacity|charge|requirement|active|guard', re.I)

FRENCH = {'efficiency':'Rendement','heater_exhaust_guard':'Protection des fumées','heater_temperature_target':'Consigne chaudière','buffer_charge':'Charge du tampon','capacity':'Capacité du tampon','force_charging_active':'Charge forcée du tampon','max_requirement':'Demande maximale','active':'Circuit actif','room_temperature_current':'Température ambiante','outdoor_temperature_average':'Température extérieure moyenne'}


def scalar(value):
    return isinstance(value, (str, int, float, bool)) and (not isinstance(value, str) or len(value) <= 150)


def allowed(key):
    return not SENSITIVE.search(key) and bool(OPERATIONAL.search(key))


def safe_inventory(data):
    if not data:
        return {}
    widgets = []
    for widget in data.widgets:
        widgets.append({
            'type': widget.type,
            'number': widget.number,
            'value_keys': sorted(k for k in widget.values if not SENSITIVE.search(k)),
            'values': {key: value for key, value in widget.values.items() if allowed(key) and scalar(value)},
            'parameters': {key: {k: v for k, v in {'value': param.value, 'min': param.minimum, 'max': param.maximum, 'step': param.step, 'unit': param.unit}.items() if scalar(v)} for key, param in widget.parameters.items() if not SENSITIVE.search(key)},
            'actions': sorted(key for key in widget.actions if not SENSITIVE.search(key)),
        })
    return {'widgets': widgets, 'meta_keys': sorted(k for k in data.meta if not SENSITIVE.search(k)), 'meta': {k: v for k, v in data.meta.items() if allowed(k) and scalar(v)}}


def discover_values(data):
    seen = set()
    for widget in data.widgets:
        for key, value in widget.values.items():
            identity = (widget.type, str(widget.number), key)
            if identity in seen or not allowed(key) or (not scalar(value) and value is not None) or key in widget.parameters:
                continue
            seen.add(identity)
            yield (*identity,)


class CloudValueSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = True

    def __init__(self, coordinator, widget_type, number, key):
        super().__init__(coordinator)
        self.widget_type = widget_type
        self.number = number
        self.key = key
        self._attr_unique_id = f'{coordinator.config_entry.entry_id}_cloud_value_{widget_type}_{number}_{key}'
        self._attr_name = 'Cloud – ' + FRENCH.get(key, f'{widget_type.replace("_", " ").title()} {key.replace("_", " ")}')
        if 'temperature' in key:
            self._attr_native_unit_of_measurement = '°C'
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self):
        for widget in self.coordinator.data.widgets:
            if widget.type == self.widget_type and str(widget.number) == self.number:
                value = widget.values.get(self.key)
                return value if scalar(value) else None
        return None
