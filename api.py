"""Client CGI Foscam (senza dipendenze da Home Assistant)."""
from __future__ import annotations

import base64
from urllib.parse import quote, unquote, urlencode
import xml.etree.ElementTree as ET

import aiohttp
from yarl import URL

FULL_DAY = str(2**48 - 1)
SCHEDULES = [f"schedule{i}" for i in range(7)]
AREAS = [f"area{i}" for i in range(10)]


class FoscamError(Exception):
    """Errore di comunicazione o risposta negativa."""


class FoscamAuthError(FoscamError):
    """Utente o password errati."""


DEFAULT_PROFILE = {
    "linkage": "10",
    "snapInterval": "2",
    "sensitivity": "1",
    "triggerInterval": "10",
    "isMovAlarmEnable": "1",
    "isPirAlarmEnable": "0",
    **dict.fromkeys(SCHEDULES, FULL_DAY),
    **{key: "1016" if i < 6 else "1023" for i, key in enumerate(AREAS)},
}


def is_enabled(cfg: dict) -> bool:
    return cfg.get("isEnable") == "1"


def is_usable(cfg: dict) -> bool:
    """True se almeno un giorno e una riga di area sono attivi."""
    return any(cfg.get(k, "0") != "0" for k in SCHEDULES) and any(cfg.get(k, "0") != "0" for k in AREAS)


def effective_config(current: dict, profile: dict) -> dict:
    """La camera fa fede; la memoria serve solo se e' spenta e azzerata."""
    if is_enabled(current) or is_usable(current):
        return dict(current)
    return {**current, **profile, "isEnable": current.get("isEnable", "0")}


def toggle_config(current: dict, profile: dict, enable: bool) -> dict:
    """Configurazione completa da rimandare per accendere o spegnere."""
    return {**effective_config(current, profile or DEFAULT_PROFILE), "isEnable": "1" if enable else "0"}


class FoscamClient:
    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, user: str, password: str) -> None:
        self._session = session
        self._base = f"http://{host}:{port}/cgi-bin/CGIProxy.fcgi"
        self._auth = {"usr": user, "pwd": password}

    async def command(self, cmd: str, **params) -> dict[str, str]:
        query = urlencode({"cmd": cmd, **params, **self._auth}, quote_via=quote, safe="")
        try:
            async with self._session.get(
                URL(f"{self._base}?{query}", encoded=True),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                response.raise_for_status()
                root = ET.fromstring(await response.text())
        except (aiohttp.ClientError, TimeoutError, ET.ParseError) as err:
            # Il messaggio originale puo' contenere l'URL con la password
            raise FoscamError(f"{cmd}: {type(err).__name__}") from None
        data = {child.tag: (child.text or "").strip() for child in root}
        result = data.pop("result", None)
        if result == "-2":
            raise FoscamAuthError(f"{cmd}: credenziali rifiutate")
        if result != "0":
            raise FoscamError(f"{cmd}: result={result}")
        return data

    async def device_info(self) -> dict[str, str]:
        data = await self.command("getDevInfo")
        return {k: unquote(v) for k, v in data.items()}

    async def motion_config(self) -> dict[str, str]:
        return await self.command("getMotionDetectConfig")

    async def set_motion_config(self, cfg: dict) -> None:
        await self.command("setMotionDetectConfig", **cfg)

    async def presets(self) -> list[str]:
        data = await self.command("getPTZPresetPointList")
        points = (unquote(data.get(f"point{i}", "")) for i in range(int(data.get("cnt", 0))))
        return [name for name in points if name]

    async def preset_command(self, cmd: str, name: str) -> None:
        await self.command(cmd, name=name)

    async def alarm_url(self) -> str:
        raw = unquote((await self.command("getAlarmHttpServer")).get("AlarmUrl", ""))
        try:
            return base64.b64decode(raw).decode()
        except ValueError:
            return raw

    async def set_alarm_url(self, url: str) -> None:
        await self.command("setAlarmHttpServer", AlarmUrl=base64.b64encode(url.encode()).decode())
