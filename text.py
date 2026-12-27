from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory

from .entity import FoscamEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AlarmUrl(entry.runtime_data, "alarm_url")])


class AlarmUrl(FoscamEntity, TextEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_max = 255

    @property
    def native_value(self):
        url = self.coordinator.data["alarm_url"]
        return url if len(url) <= 255 else None

    async def async_set_value(self, value):
        await self.coordinator.async_set_alarm_url(value)
