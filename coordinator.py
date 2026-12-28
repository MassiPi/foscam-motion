from __future__ import annotations

import asyncio
from datetime import timedelta
import logging

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    FoscamAuthError, FoscamClient, FoscamError, effective_config, is_usable, toggle_config,
)
from .const import CONF_BASE_URL, CONF_WEBHOOK_ID, DOMAIN, SCAN_SECONDS, UNLINKED_URL

_LOGGER = logging.getLogger(__name__)


class FoscamCoordinator(DataUpdateCoordinator):
    """Una istanza per camera."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: FoscamClient) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(seconds=SCAN_SECONDS),
        )
        self.client = client
        self.info: dict[str, str] = {}
        self.profile: dict[str, str] = {}
        self.motion = False
        self._has_ptz = True
        self._has_p2p = True
        self._off_timer = None
        self._lock = asyncio.Lock()
        self._store: Store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")

    @property
    def webhook_url(self) -> str | None:
        entry = self.config_entry
        if not entry.data.get(CONF_WEBHOOK_ID):
            return None
        return entry.data[CONF_BASE_URL].rstrip("/") + webhook.async_generate_path(entry.data[CONF_WEBHOOK_ID])

    @callback
    def register_webhook(self) -> None:
        if not (webhook_id := self.config_entry.data.get(CONF_WEBHOOK_ID)):
            return

        async def handle(hass, webhook_id, request) -> None:
            self.motion_detected()

        webhook.async_register(
            self.hass, DOMAIN, f"Foscam Motion {self.config_entry.title}", webhook_id, handle,
            local_only=True, allowed_methods=["GET", "POST"],
        )

    @callback
    def unregister_webhook(self) -> None:
        if webhook_id := self.config_entry.data.get(CONF_WEBHOOK_ID):
            webhook.async_unregister(self.hass, webhook_id)

    def _save_webhook_id(self, webhook_id: str | None) -> None:
        self.hass.config_entries.async_update_entry(
            self.config_entry, data={**self.config_entry.data, CONF_WEBHOOK_ID: webhook_id}
        )

    async def async_link(self) -> None:
        if not self.config_entry.data.get(CONF_WEBHOOK_ID):
            self._save_webhook_id(webhook.async_generate_id())
            self.register_webhook()
        await self.async_set_alarm_url(self.webhook_url)

    async def async_unlink(self) -> None:
        """Toglie l'URL dalla camera (solo se e' il nostro) ed elimina il webhook."""
        try:
            async with self._lock:
                if self.webhook_url and await self.client.alarm_url() == self.webhook_url:
                    await self.client.set_alarm_url(UNLINKED_URL)
                    if await self.client.alarm_url() != UNLINKED_URL:
                        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="url_not_changed")
        except FoscamError as err:
            raise HomeAssistantError(str(err)) from err
        self.unregister_webhook()
        self._save_webhook_id(None)
        self.cancel_timer()
        self.motion = False
        await self.async_refresh()

    async def _async_setup(self) -> None:
        self.profile = await self._store.async_load() or {}
        try:
            self.info = await self.client.device_info()
        except FoscamAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FoscamError as err:
            raise UpdateFailed(str(err)) from err
        try:
            await self.client.presets()
        except FoscamError:
            self._has_ptz = False  # camera senza PTZ: niente entita' preset
        try:
            await self.client.command("getP2PEnable")
        except FoscamError:
            self._has_p2p = False

    async def _async_update_data(self) -> dict:
        try:
            async with self._lock:
                cfg = await self.client.motion_config()
                url = await self.client.alarm_url()
                presets = await self.client.presets() if self._has_ptz else None
                p2p = (await self.client.command("getP2PEnable")).get("enable") if self._has_p2p else None
        except FoscamAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FoscamError as err:
            raise UpdateFailed(str(err)) from err
        _LOGGER.debug("%s letto: isEnable=%s alarm_url=%s", self.name, cfg.get("isEnable"), url)
        if is_usable(cfg):
            await self._remember(cfg)
        return {"motion": effective_config(cfg, self.profile), "alarm_url": url, "presets": presets, "p2p": p2p}

    async def _remember(self, cfg: dict) -> None:
        profile = {k: v for k, v in cfg.items() if k != "isEnable"}
        if profile != self.profile:
            self.profile = profile
            await self._store.async_save(profile)

    async def async_set_motion(self, enable: bool) -> None:
        """Legge, rimanda tutto cambiando solo isEnable, rilegge."""
        try:
            async with self._lock:
                current = await self.client.motion_config()
                if is_usable(current):
                    await self._remember(current)
                await self.client.set_motion_config(toggle_config(current, self.profile, enable))
        except FoscamError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_refresh()

    async def async_set_p2p(self, enable: bool) -> None:
        try:
            async with self._lock:
                await self.client.command("setP2PEnable", enable=int(enable))
        except FoscamError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_refresh()

    async def async_reboot(self) -> None:
        try:
            async with self._lock:
                await self.client.command("rebootSystem")
        except FoscamError as err:
            raise HomeAssistantError(str(err)) from err

    async def async_preset(self, cmd: str, name: str) -> None:
        if not self._has_ptz:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="no_ptz")
        try:
            async with self._lock:
                await self.client.preset_command(cmd, name)
        except FoscamError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_refresh()

    async def async_set_alarm_url(self, url: str) -> None:
        try:
            async with self._lock:
                await self.client.set_alarm_url(url)
        except FoscamError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_refresh()

    @callback
    def motion_detected(self) -> None:
        """Chiamata dal webhook. Il sensore si spegne da solo."""
        self.motion = True
        self.cancel_timer()
        interval = int((self.data or {}).get("motion", {}).get("triggerInterval", 5))
        self._off_timer = async_call_later(self.hass, interval + 7, self._motion_off)
        self.async_update_listeners()

    @callback
    def _motion_off(self, _now) -> None:
        self._off_timer = None
        self.motion = False
        self.async_update_listeners()

    @callback
    def cancel_timer(self) -> None:
        if self._off_timer:
            self._off_timer()
            self._off_timer = None
