"""Configurazione del movimento in sola lettura."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory

from .api import AREAS, SCHEDULES
from .entity import FoscamEntity

SENSITIVITY = {"4": "lowest", "3": "very_low", "0": "low", "1": "normal", "2": "high"}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
# Ogni combinazione dei 4 bit (suono, email, foto, registrazione) ha la sua traduzione
ACTIONS = [f"v{i}" for i in range(16)] + ["other"]


def linkage(cfg):
    value = int(cfg.get("linkage", 0))
    return (f"v{value}" if value < 16 else "other"), {"value": value}


def sensitivity(cfg):
    value = cfg.get("sensitivity", "")
    return SENSITIVITY.get(value), {"value": value}


def trigger(cfg):
    value = int(cfg.get("triggerInterval", 0))
    return value + 5, {"camera_value": value}


def snap(cfg):
    return int(cfg.get("snapInterval", 0)), {}


def ranges(mask):
    """Bitmap di 48 mezz'ore -> '08:00-18:00, ...'."""
    out, start = [], None
    for i in range(49):
        on = i < 48 and mask >> i & 1
        if on and start is None:
            start = i
        elif not on and start is not None:
            out.append("-".join(f"{x // 2:02d}:{x % 2 * 30:02d}" for x in (start, i)))
            start = None
    return ", ".join(out) or "-"


def schedule(cfg):
    masks = [int(cfg.get(key, 0)) for key in SCHEDULES]
    if all(m == 2**48 - 1 for m in masks):
        state = "always"
    elif not any(masks):
        state = "never"
    else:
        state = "custom"
    return state, {day: ranges(m) for day, m in zip(DAYS, masks)}


def area(cfg):
    rows = [int(cfg.get(key, 0)) for key in AREAS]
    cells = sum(bin(r & 1023).count("1") for r in rows)
    grid = {f"row_{n:02d}": "".join("■" if r >> c & 1 else "□" for c in range(10)) for n, r in enumerate(rows, 1)}
    return cells, grid


# chiave: (lettore, unita', valori possibili)
SENSORS = {
    "linkage": (linkage, None, ACTIONS),
    "sensitivity": (sensitivity, None, list(SENSITIVITY.values())),
    "trigger_interval": (trigger, "s", None),
    "snap_interval": (snap, "s", None),
    "schedule": (schedule, None, ["always", "never", "custom"]),
    "area": (area, None, None),
}


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(MotionSensor(entry.runtime_data, key, *spec) for key, spec in SENSORS.items())


class MotionSensor(FoscamEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key, reader, unit, options):
        super().__init__(coordinator, key)
        self._reader = reader
        self._attr_native_unit_of_measurement = unit
        if options:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = options

    @property
    def native_value(self):
        return self._reader(self.motion_cfg)[0]

    @property
    def extra_state_attributes(self):
        return self._reader(self.motion_cfg)[1]
