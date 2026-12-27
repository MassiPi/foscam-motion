from homeassistant.components.select import SelectEntity

from .entity import FoscamEntity

PLACEHOLDER = "placeholder"  # tradotto: "Seleziona" / "Select"

async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    if c.data["presets"] is not None:
        async_add_entities([Preset(c, "preset")])


class Preset(FoscamEntity, SelectEntity):
    """Funziona da comando: la camera non dice dove si trova, quindi torna sempre al segnaposto."""

    _current = PLACEHOLDER

    @property
    def options(self):
        return [PLACEHOLDER, *(self.coordinator.data["presets"] or [])]

    @property
    def current_option(self):
        return self._current

    async def async_select_option(self, option):
        if option == PLACEHOLDER:
            return
        # Mostra la scelta mentre il comando e' in corso, cosi' l'interfaccia vede il ritorno
        self._current = option
        self.async_write_ha_state()
        try:
            await self.coordinator.async_preset("ptzGotoPresetPoint", option)
        finally:
            self._current = PLACEHOLDER
            self.async_write_ha_state()
