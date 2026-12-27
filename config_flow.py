from __future__ import annotations

import voluptuous as vol

from homeassistant.components import webhook
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE, ConfigFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .api import FoscamAuthError, FoscamClient, FoscamError
from .const import CONF_BASE_URL, CONF_WEBHOOK_ID, DOMAIN


class FoscamMotionConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._form("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._form("reconfigure", user_input)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._form("reauth_confirm", user_input)

    async def _form(self, step, user_input):
        errors = {}
        entry = None
        if self.source == SOURCE_RECONFIGURE:
            entry = self._get_reconfigure_entry()
        elif self.source == SOURCE_REAUTH:
            entry = self._get_reauth_entry()

        if user_input is not None:
            client = FoscamClient(
                async_get_clientsession(self.hass), user_input[CONF_HOST], user_input[CONF_PORT],
                user_input[CONF_USERNAME], user_input[CONF_PASSWORD],
            )
            try:
                info = await client.device_info()
                await client.motion_config()
                await client.alarm_url()
            except FoscamAuthError:
                errors["base"] = "invalid_auth"
            except FoscamError:
                errors["base"] = "cannot_connect"
            else:
                mac = info.get("mac", "")
                unique = format_mac(mac) if mac else f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}"
                if entry:
                    return self.async_update_reload_and_abort(entry, data_updates=user_input)
                await self.async_set_unique_id(unique)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=info.get("devName") or user_input[CONF_HOST],
                    data={**user_input, CONF_WEBHOOK_ID: webhook.async_generate_id()},
                )

        defaults = user_input or (dict(entry.data) if entry else {})
        try:
            base_url = get_url(self.hass, allow_external=False)
        except NoURLAvailableError:
            base_url = "http://homeassistant.lan:8123"
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, vol.UNDEFINED)): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, 80)): int,
                vol.Required(CONF_USERNAME, default=defaults.get(CONF_USERNAME, vol.UNDEFINED)): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Required(CONF_BASE_URL, default=defaults.get(CONF_BASE_URL, base_url)): str,
            }
        )
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)
