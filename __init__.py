"""Foscam Motion: movimento, alarm URL e webhook."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FoscamClient
from .const import DOMAIN
from .coordinator import FoscamCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SELECT, Platform.SENSOR, Platform.SWITCH, Platform.TEXT]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PRESET_SERVICES = {"save_preset": "ptzAddPresetPoint", "delete_preset": "ptzDeletePresetPoint"}
PRESET_SCHEMA = vol.Schema({vol.Required("device_id"): cv.string, vol.Required("name"): vol.All(cv.string, vol.Length(min=1))})


async def async_setup(hass: HomeAssistant, config) -> bool:
    def coordinator_for(call: ServiceCall) -> FoscamCoordinator:
        device = dr.async_get(hass).async_get(call.data["device_id"])
        entry = next(
            (e for e in hass.config_entries.async_entries(DOMAIN)
             if device and e.entry_id in device.config_entries and e.state is ConfigEntryState.LOADED),
            None,
        )
        if entry is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="camera_not_found")
        return entry.runtime_data

    async def preset(call: ServiceCall) -> None:
        await coordinator_for(call).async_preset(PRESET_SERVICES[call.service], call.data["name"])

    for service in PRESET_SERVICES:
        hass.services.async_register(DOMAIN, service, preset, schema=PRESET_SCHEMA)
    return True


def _remove_old_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Toglie i controlli di configurazione delle versioni fino alla 0.3."""
    old = {("number", "triggerInterval"), ("number", "linkage"), ("select", "sensitivity"),
           ("switch", "isMovAlarmEnable"), ("switch", "isPirAlarmEnable"),
           ("sensor", "webhook_url")}
    registry = er.async_get(hass)
    unique = entry.unique_id or entry.entry_id
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (item.domain, item.unique_id.removeprefix(f"{unique}_")) in old:
            registry.async_remove(item.entity_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    data = entry.data
    client = FoscamClient(
        async_get_clientsession(hass), data[CONF_HOST], data[CONF_PORT], data[CONF_USERNAME], data[CONF_PASSWORD]
    )
    coordinator = FoscamCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    _remove_old_entities(hass, entry)

    coordinator.register_webhook()
    entry.async_on_unload(coordinator.unregister_webhook)
    entry.async_on_unload(coordinator.cancel_timer)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
