"""Read-only inventory of the installation's portal parameters."""
from __future__ import annotations

from urllib.parse import urlencode

from .const import API_URL, DOMAIN
from .diagnostic_data import safe_inventory


def rows(payload):
    result = payload.get('data', []) if isinstance(payload, dict) else payload
    return result if isinstance(result, list) else []


def public_parameter(row):
    # Explicit fields only: never return account data, URLs or credentials.
    return {key: row[key] for key in ('id', 'alias', 'description', 'label', 'text', 'type', 'category', 'unit', 'value', 'default', 'min', 'max', 'step', 'items', 'readonly', 'read_only', 'writable') if key in row and not (key == 'type' and row[key] == 'PASSWORD')}


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    client = coordinator.client
    base = f'{API_URL}/installations/{client.installation_id}'
    result = {'widgets': safe_inventory(coordinator.data), 'parameter_groups': [], 'errors': []}
    try:
        installation = await client._async_get(base + '?' + urlencode({'with': 'devices'}))
        installation = installation.get('data', installation)
        tabs = rows(await client._async_get(base + '/fetch-parameter-tabs'))
    except Exception as exc:
        result['errors'].append(type(exc).__name__)
        return result
    for device in installation.get('devices', []):
        for tab in tabs:
            key = tab.get('key')
            if not key:
                continue
            group = {'device_type': device.get('series'), 'tab': key, 'readonly': tab.get('readonly'), 'parameters': []}
            result['parameter_groups'].append(group)
            try:
                for page in range(1, 21):
                    query = urlencode({'filterLevel': key, 'page': page, 'per_page': 100})
                    payload = await client._async_get(f'{API_URL}/devices/{device["id"]}/parameters?{query}')
                    parameters = rows(payload)
                    group['parameters'].extend(public_parameter(row) for row in parameters if isinstance(row, dict) and row.get('type') not in ('PASSWORD', 'STRING'))
                    meta = payload.get('meta', {}) if isinstance(payload, dict) else {}
                    if not parameters or page >= (meta.get('last_page') or 1):
                        break
            except Exception as exc:
                group['error'] = type(exc).__name__
    return result
