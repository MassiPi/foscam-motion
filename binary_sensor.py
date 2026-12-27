from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import FoscamEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    async_add_entities([
        Motion(c, "motion"),
        Linked(c, "webhook_linked"),
        Flag(c, "isMovAlarmEnable"),
        Flag(c, "isPirAlarmEnable"),
    ])


class Motion(FoscamEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.MOTION

    @property
    def available(self):
        # Utile solo se la camera punta al nostro webhook
        url = self.coordinator.webhook_url
        return url is not None and self.coordinator.data["alarm_url"] == url

    @property
    def is_on(self):
        return self.coordinator.motion


class Linked(FoscamEntity, BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self):
        url = self.coordinator.webhook_url
        return url is not None and self.coordinator.data["alarm_url"] == url

    @property
    def extra_state_attributes(self):
        return {"webhook_url": self.coordinator.webhook_url}


class Flag(FoscamEntity, BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self._key = key

    @property
    def is_on(self):
        return self.motion_cfg.get(self._key) == "1"
