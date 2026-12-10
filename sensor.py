"""Support for Leviton Decora Smart Wi-Fi sensor entities."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, cast, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from . import LevitonConfigEntry
from .api.const import GFCIStatus
from .entity import LevitonEntity


@dataclass(frozen=True)
class LevitonSensorEntityDescription(SensorEntityDescription):
    """Class to describe a Leviton Decora Smart Wi-Fi sensor entity."""

    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    is_supported: Callable[[Any], bool] = lambda device: True
    translation_key: str | None = "all"


SENSOR_DESCRIPTIONS: list[LevitonSensorEntityDescription] = [
    LevitonSensorEntityDescription(
        key="bridge_id",
        name="Bridge ID",
        icon="mdi:identifier",
        is_supported=lambda device: device.has_bridge,
    ),
    LevitonSensorEntityDescription(
        key="bridge_serial",
        name="Bridge Serial",
        icon="mdi:hubspot",
        is_supported=lambda device: device.has_bridge,
    ),
    LevitonSensorEntityDescription(
        key="fault_status",
        name="Fault Status",
        device_class=SensorDeviceClass.ENUM,
        options=[status.value for status in GFCIStatus],
        icon="mdi:lightning-bolt-circle",
        is_supported=lambda device: device.is_gfci,
    ),
    LevitonSensorEntityDescription(
        key="local_ip",
        name="IP Address",
        icon="mdi:ip",
    ),
    LevitonSensorEntityDescription(
        key="matter_manual_code",
        name="Matter Pairing Code",
        icon="mdi:qrcode",
        is_supported=lambda device: device.is_matter_capable,
    ),
    LevitonSensorEntityDescription(
        key="signal_strength",
        name="Signal Strength",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        icon="mdi:wifi",
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LevitonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Leviton Decora Smart Wi-Fi sensor entity based on a config entry."""
    entry = config_entry.runtime_data
    conf_residences = entry.residences
    conf_devices = entry.devices
    coordinator = entry.coordinator
    entities: list[LevitonSensorEntity] = []

    for residence in coordinator.data.residences:
        if residence.id in conf_residences:
            entities.extend(
                LevitonSensorEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    residence_id=residence.id,
                    entity_description=description,
                )
                for description in SENSOR_DESCRIPTIONS
                if hasattr(residence, description.key)
            )

            for device in residence.devices:
                if device.id in conf_devices:
                    entities.extend(
                        LevitonSensorEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            residence_id=residence.id,
                            device_id=device.id,
                            entity_description=description,
                        )
                        for description in SENSOR_DESCRIPTIONS
                        if (
                            hasattr(device, description.key)
                            and description.is_supported(device)
                        )
                    )

    async_add_entities(entities)


class LevitonSensorEntity(SensorEntity, LevitonEntity):
    """Representation of a Leviton Decora Smart Wi-Fi sensor entity."""

    entity_description: LevitonSensorEntityDescription

    @property
    @override
    def native_value(self) -> StateType | date | datetime:
        """Return the value reported by the sensor."""
        return cast(
            StateType | date | datetime,
            getattr(self.target, self.entity_description.key),
        )
