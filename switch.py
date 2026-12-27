from homeassistant.components.switch import SwitchEntity

from .entity import FoscamEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MotionSwitch(entry.runtime_data, "isEnable")])


class MotionSwitch(FoscamEntity, SwitchEntity):
    @property
    def is_on(self):
        return self.motion_cfg.get("isEnable") == "1"

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_set_motion(True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_set_motion(False)
