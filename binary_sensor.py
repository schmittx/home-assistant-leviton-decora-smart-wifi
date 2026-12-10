"""Support for Leviton Decora Smart Wi-Fi binary sensor entities."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast, override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LevitonConfigEntry
from .entity import LevitonEntity


@dataclass(frozen=True)
class LevitonBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Class to describe a Leviton Decora Smart Wi-Fi binary sensor entity."""

    is_supported: Callable[[Any], bool] = lambda device: device.has_motion_sensor


BINARY_SENSOR_DESCRIPTIONS: list[LevitonBinarySensorEntityDescription] = [
    LevitonBinarySensorEntityDescription(
        key="fault_detected",
        name="Fault Detected",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_supported=lambda device: device.is_gfci,
    ),
    LevitonBinarySensorEntityDescription(
        key="motion_occupied",
        name="Occupancy Detected",
        device_class=BinarySensorDeviceClass.OCCUPANCY,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LevitonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Leviton Decora Smart Wi-Fi binary sensor entity based on a config entry."""
    entry = config_entry.runtime_data
    conf_residences = entry.residences
    conf_devices = entry.devices
    coordinator = entry.coordinator
    entities: list[LevitonBinarySensorEntity] = []

    for residence in coordinator.data.residences:
        if residence.id in conf_residences:
            for device in residence.devices:
                if device.id in conf_devices:
                    entities.extend(
                        LevitonBinarySensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            residence_id=residence.id,
                            device_id=device.id,
                            entity_description=description,
                        )
                        for description in BINARY_SENSOR_DESCRIPTIONS
                        if (
                            hasattr(device, description.key)
                            and description.is_supported(device)
                        )
                    )

    async_add_entities(entities)


class LevitonBinarySensorEntity(BinarySensorEntity, LevitonEntity):
    """Representation of a Leviton Decora Smart Wi-Fi binary sensor entity."""

    entity_description: LevitonBinarySensorEntityDescription

    @property
    @override
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        return cast(bool | None, getattr(self.device, self.entity_description.key))
