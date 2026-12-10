"""Support for Leviton Decora Smart Wi-Fi light entities."""

from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.light import (
    ColorMode,
    LightEntity,
    LightEntityDescription,
    LightServiceArgument,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LevitonConfigEntry
from .entity import LevitonEntity


@dataclass(frozen=True)
class LevitonLightEntityDescription(LightEntityDescription):
    """Class to describe a Leviton Decora Smart Wi-Fi light entity."""


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LevitonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Leviton Decora Smart Wi-Fi light entity based on a config entry."""
    entry = config_entry.runtime_data
    conf_residences = entry.residences
    conf_devices = entry.devices
    coordinator = entry.coordinator
    entities: list[LevitonLightEntity] = []

    for residence in coordinator.data.residences:
        if residence.id in conf_residences:
            entities.extend(
                LevitonLightEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    residence_id=residence.id,
                    device_id=device.id,
                    entity_description=LevitonLightEntityDescription(
                        key="light",
                        name=None,
                    ),
                )
                for device in residence.devices
                if (device.id in conf_devices and device.is_light)
            )

    async_add_entities(entities)


class LevitonLightEntity(LightEntity, LevitonEntity):
    """Representation of a Leviton Decora Smart Wi-Fi light entity."""

    entity_description: LevitonLightEntityDescription

    @property
    @override
    def is_on(self) -> bool:
        """Return True if entity is on."""
        return self.device is not None and self.device.is_on

    @property
    @override
    def brightness(self) -> int | None:
        """Return the brightness of this light between 0..255."""
        if self.device is not None and self.device.brightness is not None:
            return int(self.device.brightness * 255 / 100)
        return None

    @property
    @override
    def color_mode(self) -> ColorMode:
        """Return the color mode of the light."""
        if self.device is not None and self.device.can_set_level:
            return ColorMode.BRIGHTNESS
        return ColorMode.ONOFF

    @property
    @override
    def supported_color_modes(self) -> set[ColorMode]:
        """Flag supported color modes."""
        if self.device is not None and self.device.can_set_level:
            return {ColorMode.BRIGHTNESS}
        return {ColorMode.ONOFF}

    @override
    def turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        if self.device is not None:
            if LightServiceArgument.BRIGHTNESS in kwargs:
                self.device.set_brightness(
                    int(kwargs[LightServiceArgument.BRIGHTNESS] * 100 / 255)
                )
            else:
                self.device.turn_on()

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        await super().async_turn_on(**kwargs)
        await self.coordinator.async_request_refresh()

    @override
    def turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        if self.device is not None:
            self.device.turn_off()

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        await super().async_turn_off(**kwargs)
        await self.coordinator.async_request_refresh()
