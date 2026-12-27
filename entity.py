from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import FoscamCoordinator


class FoscamEntity(CoordinatorEntity[FoscamCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: FoscamCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        info = coordinator.info
        unique = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{unique}_{key}"
        self._attr_translation_key = key.lower()
        mac = info.get("mac")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, unique)},
            connections={(CONNECTION_NETWORK_MAC, format_mac(mac))} if mac else set(),
            manufacturer="Foscam",
            name=info.get("devName") or entry.title,
            model=info.get("productName"),
            sw_version=info.get("firmwareVer"),
            hw_version=info.get("hardwareVer"),
            serial_number=info.get("serialNo"),
        )

    @property
    def motion_cfg(self) -> dict:
        return self.coordinator.data["motion"]
