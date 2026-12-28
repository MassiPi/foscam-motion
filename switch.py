from homeassistant.components.switch import SwitchEntity

from .entity import FoscamEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    entities = [MotionSwitch(c, "isEnable")]
    if c.data["p2p"] is not None:
        entities.append(P2PSwitch(c, "p2p"))
    async_add_entities(entities)


class MotionSwitch(FoscamEntity, SwitchEntity):
    @property
    def is_on(self):
        return self.motion_cfg.get("isEnable") == "1"

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_set_motion(True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_set_motion(False)


class P2PSwitch(FoscamEntity, SwitchEntity):
    @property
    def is_on(self):
        return self.coordinator.data["p2p"] == "1"

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_set_p2p(True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_set_p2p(False)
