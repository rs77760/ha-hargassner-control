"""Read and edit manufacturer-authorized settings through the portal's parameter API."""
from __future__ import annotations

import math
import re
import asyncio
import voluptuous as vol
from time import monotonic
from datetime import datetime
from urllib.parse import quote, urlencode

from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.service import async_register_admin_service

from .api_client import HargassnerApiError
from .const import API_URL, DOMAIN
from .diagnostics import rows


TYPES = {'NUMERIC', 'SELECT', 'TIME', 'DAILY', 'WEEKLY'}
PERIOD = re.compile(r'^T(?:[01]\d|2[0-3]):(?:[0-5]\d)PT(?:(\d+)H)?(?:(\d+)M)?$')
INSTALLER_IDS = ('A1','A3','A4','A5','A6','A6a','A6b','A6c','A6e','A7','A8','A8a','A8b','A8c','A9','A10','A99','A100','A101a','A103','C1a','C1b','C2','C2a','C2b','C2c','C3','C3a','C3b','C4','C4a','C4b','C4c','C4d','C4e','C5','C5a','C6a','C7','C8','C9','D1','D1a','D1b','D1d','D1f','D1g','D2','D3','D4','D5','D6','D7','D8','D9','D10','D11a','D12','D13','D17','D23','D24','D25','D32','D33','D40a','D41','D42','D42a','D43','D44','D44a','D45','D50','D65','D66','D71','D73','D75','E1','G1','G2','G2a','G2b','G4','G4a','G4b')


def translate(text):
    replacements = {'über gem. Außentemperatur': 'selon la température extérieure moyenne', 'Heizkreis B': 'Zone B', 'Urlaubszeit': 'Période de congés', 'Tagesuhr Mo-So': 'Journalier du lundi au dimanche', 'Wochenuhr': 'Hebdomadaire', 'Zirkulationspumpe': 'Pompe de bouclage', 'Auslauf Solltemperatur Kaskade': 'Consigne de sortie en cascade', 'Heizung aus': 'Arrêt chauffage', 'Boiler B': 'Ballon B', 'Ja (mit Spülung)': 'Oui (avec rinçage)'}
    for original, french in replacements.items():
        text = text.replace(original, french)
    return text


def editable(row, tab):
    return tab in ('customer', 'setup', 'heating_curve') and row.get('type') in TYPES and not row.get('readonly') and not row.get('read_only') and row.get('writable') is not False


def public(row):
    data = {k: row[k] for k in ('id', 'text', 'type', 'unit', 'value', 'default', 'range', 'increment', 'selected', 'items', 'times', 'limit') if k in row}
    data['text'] = translate(str(data.get('text', data.get('id', 'Paramètre'))))
    if data.get('type') == 'SELECT' and isinstance(data.get('items'), (list, dict)):
        items = data['items']
        data['items'] = {str(k): translate(str(v)) for k, v in (items.items() if isinstance(items, dict) else enumerate(items))}
    return data


def validate_ranges(times):
    if not isinstance(times, list) or len(times) > 3:
        raise HomeAssistantError('Trois plages horaires maximum')
    for time in times:
        match = PERIOD.fullmatch(time) if isinstance(time, str) else None
        if not match:
            raise HomeAssistantError('Plage horaire invalide')
        duration = int(match[1] or 0) * 60 + int(match[2] or 0)
        hour, minute = map(int, time[1:6].split(':'))
        if duration <= 0 or duration % 15 or minute % 15 or hour * 60 + minute + duration > 1440:
            raise HomeAssistantError('Utilisez des quarts d’heure dans la même journée')


def validate(row, payload):
    kind = row['type']
    if kind == 'NUMERIC':
        value = payload.get('value')
        bounds, step = row.get('range'), row.get('increment')
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or not isinstance(bounds, list) or not bounds or not isinstance(step, (int, float)) or step <= 0:
            raise HomeAssistantError('Valeur ou limites constructeur indisponibles')
        if not min(bounds) <= value <= max(bounds) or not math.isclose((value-min(bounds))/step, round((value-min(bounds))/step), abs_tol=1e-6):
            raise HomeAssistantError('Valeur hors limites ou pas autorisé')
        return {'value': value}
    if kind == 'SELECT':
        options = row.get('items')
        selected = payload.get('selected')
        choices = list(range(len(options))) if isinstance(options, list) else [int(k) for k in options] if isinstance(options, dict) else []
        if type(selected) is not int or selected not in choices:
            raise HomeAssistantError('Choix invalide')
        return {'selected': selected}
    if kind == 'TIME':
        value = payload.get('value')
        try:
            parsed = datetime.fromisoformat(value)
        except (ValueError, TypeError) as exc:
            raise HomeAssistantError('Date invalide') from exc
        if parsed.tzinfo is not None:
            raise HomeAssistantError('Date locale attendue')
        return {'value': parsed.isoformat(timespec='seconds')}
    if kind == 'DAILY':
        times = payload.get('times')
        validate_ranges(times)
        return {'times': times}
    if kind == 'WEEKLY':
        items = payload.get('items')
        if not isinstance(items, list) or len(items) > min(7, row.get('limit') or 7):
            raise HomeAssistantError('Programme hebdomadaire invalide')
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get('days'), list) or not set(item['days']) <= {'MO','TU','WE','TH','FR','SA','SU'}:
                raise HomeAssistantError('Jours invalides')
            validate_ranges(item.get('times'))
            if len(item['times']) > 2:
                raise HomeAssistantError('Deux plages par groupe de jours maximum')
        return {'items': [{'days': item['days'], 'times': item['times']} for item in items]}
    raise HomeAssistantError('Type de réglage non modifiable')


async def register_portal_service(hass):
    installer_cache = {}

    async def installer_details(client, device_id):
        cached = installer_cache.get(device_id)
        if cached and monotonic()-cached[0] < 600:
            return cached[1]
        result = []
        semaphore = asyncio.Semaphore(3)
        async def read_parameter(pid):
            async with semaphore:
                try:
                    payload = await client._async_get(f'{API_URL}/devices/{device_id}/parameters/{pid}')
                    row = payload.get('data', {})
                    if str(row.get('id')).lower() == pid.lower() and row.get('type') in TYPES:
                        return row
                except HargassnerApiError as exc:
                    if exc.status not in (400,401,403,404,422):
                        raise
                return None
        for start in range(0,len(INSTALLER_IDS),12):
            batch = await asyncio.gather(*(read_parameter(pid) for pid in INSTALLER_IDS[start:start+12]),return_exceptions=True)
            result.extend(row for row in batch if isinstance(row,dict))
        installer_cache[device_id] = (monotonic(), result)
        return result

    async def handle(call):
        entries = hass.data.get(DOMAIN, {})
        if len(entries) != 1:
            raise HomeAssistantError('Une installation Hargassner unique est nécessaire')
        client = next(iter(entries.values())).client
        base = f'{API_URL}/installations/{client.installation_id}'
        action = call.data.get('action')
        if action not in ('list', 'detail', 'update'):
            raise HomeAssistantError('Action inconnue')
        installation = await client._async_get(base + '?' + urlencode({'with': 'devices'}))
        installation = installation.get('data', installation)
        devices = installation.get('devices', [])
        tabs = rows(await client._async_get(base + '/fetch-parameter-tabs'))
        installer_readonly = any(tab.get('readonly') for tab in tabs if tab.get('key') == 'installer')
        found = []
        for device in devices:
            for tab in tabs:
                key = tab.get('key')
                if key not in ('customer', 'setup'):
                    continue
                for page in range(1, 21):
                    query = urlencode({'filterLevel': key, 'page': page, 'per_page': 100})
                    payload = await client._async_get(f'{API_URL}/devices/{device["id"]}/parameters?{query}')
                    parameters = rows(payload)
                    if not parameters:
                        break
                    for row in parameters:
                        if row.get('type') not in TYPES:
                            continue
                        item = public(row)
                        item.update(device=str(device['id']), tab=key, editable=editable(row,key) and not tab.get('readonly'))
                        found.append(item)
                    if page >= (payload.get('meta', {}).get('last_page') or 1):
                        break
            # The portal uses filterLevel for its own parameter table. Read
            # the installer group without changing the account's permissions.
            known_ids = {str(item['id']) for item in found if item['device'] == str(device['id'])}
            try:
                for page in range(1, 21):
                    query = urlencode({'filterLevel': 'installer', 'page': page, 'per_page': 100})
                    payload = await client._async_get(f'{API_URL}/devices/{device["id"]}/parameters?{query}')
                    parameters = rows(payload)
                    for row in parameters:
                        if row.get('type') not in TYPES or str(row.get('id')) in known_ids or str(row.get('id')).upper() == 'A2':
                            continue
                        item = public(row)
                        item.update(device=str(device['id']), tab='heating_curve', editable=editable(row,'heating_curve') and not installer_readonly)
                        found.append(item)
                        known_ids.add(str(row.get('id')))
                    if not parameters or page >= (payload.get('meta', {}).get('last_page') or 1):
                        break
            except HargassnerApiError as exc:
                if exc.status not in (400,401,403,404,422):
                    raise
            if not any(item['tab'] == 'heating_curve' and item['device'] == str(device['id']) for item in found):
                for row in await installer_details(client, str(device['id'])):
                    if str(row.get('id')) in known_ids:
                        continue
                    item = public(row)
                    item.update(device=str(device['id']), tab='heating_curve', editable=editable(row,'heating_curve') and not installer_readonly)
                    found.append(item)
                    known_ids.add(str(row.get('id')))
            # A2 is the documented radiator curve slope. Ask only for this
            # specific parameter using the user's existing portal session.
            try:
                candidate = await client._async_get(f'{API_URL}/devices/{device["id"]}/parameters/A2')
                slope = candidate.get('data', {})
                if str(slope.get('id')).upper() == 'A2' and slope.get('type') == 'NUMERIC' and re.search(r'pente|steilheit', str(slope.get('text','')), re.I):
                    item = public(slope)
                    item.update(device=str(device['id']), tab='heating_curve', editable=editable(slope,'heating_curve') and not installer_readonly)
                    found.insert(0,item)
            except HargassnerApiError as exc:
                if exc.status not in (401,403,404):
                    raise
        if action == 'list':
            return {'parameters': found}
        target = next((p for p in found if p['device'] == str(call.data.get('device')) and str(p['id']) == str(call.data.get('id')) and p['tab'] == call.data.get('tab')), None)
        if target is None:
            raise HomeAssistantError('Paramètre introuvable')
        url = f'{API_URL}/devices/{quote(target["device"], safe="")}/parameters/{quote(str(target["id"]), safe="")}'
        response = await client._async_request('GET', url)
        if response.status != 200:
            response.release()
            raise HargassnerApiError(response.status, 'Lecture du paramètre')
        etag = response.headers.get('ETag')
        detail = (await response.json(content_type=None))['data']
        if action == 'detail':
            return {'parameter': {**public(detail), 'editable': target['editable'] and editable(detail,target['tab']) and bool(etag), 'etag': etag}}
        if not target['editable'] or not editable(detail,target['tab']) or not etag or etag != call.data.get('etag'):
            raise HomeAssistantError('Paramètre protégé ou modifié depuis son ouverture ; rechargez-le')
        if not call.data.get('confirmed'):
            raise HomeAssistantError('Confirmation nécessaire')
        values = validate(detail, call.data.get('value', {}))
        # Compare related manufacturer constraints at the time of writing.
        if target['tab'] == 'heating_curve' and str(target['id']).upper() in ('A3','C4','C4C'):
            related_id = 'A4' if str(target['id']).upper() == 'A3' else 'C4a'
            related = await client._async_get(f'{API_URL}/devices/{quote(target["device"], safe="")}/parameters/{related_id}')
            limit = related.get('data', {}).get('value')
            margin = 10 if str(target['id']).upper() == 'C4C' else 0
            if not isinstance(limit, (int,float)) or values['value'] > limit-margin:
                raise HomeAssistantError('La valeur dépasse la limite du réglage associé')
        if all(detail.get(k) == v for k,v in values.items()):
            return {'confirmed': True, 'unchanged': True}
        await client._async_fetch_token()
        async with client._session.patch(url, headers={**client._headers(), 'If-Match': etag}, json=values) as write_response:
            if write_response.status not in (200, 204):
                raise HomeAssistantError(f'Le portail a refusé la modification (HTTP {write_response.status})')
        after = await client._async_get(url)
        if any(after.get('data', {}).get(k) != v for k,v in values.items()):
            raise HomeAssistantError('Modification non confirmée par le portail ; actualisez le paramètre')
        return {'confirmed': True, 'parameter': public(after['data'])}

    schema = vol.Schema({vol.Required('action'): vol.In(('list','detail','update')), vol.Optional('device'): vol.Coerce(str), vol.Optional('id'): vol.Coerce(str), vol.Optional('tab'): str, vol.Optional('etag'): str, vol.Optional('confirmed'): bool, vol.Optional('value'): dict})
    async_register_admin_service(hass, DOMAIN, 'portal_parameter', handle, schema=schema, supports_response=SupportsResponse.ONLY)
