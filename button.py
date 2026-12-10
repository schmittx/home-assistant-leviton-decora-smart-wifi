"""Support for Leviton Decora Smart Wi-Fi button entities."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LevitonConfigEntry
from .entity import LevitonEntity


@dataclass(frozen=True)
class LevitonButtonEntityDescription(ButtonEntityDescription):
    """Class to describe a Leviton Decora Smart Wi-Fi button entity."""

    entity_category: EntityCategory | None = EntityCategory.CONFIG
    is_supported: Callable[[Any], bool] = lambda device: True


BUTTON_DESCRIPTIONS: list[LevitonButtonEntityDescription] = [
    LevitonButtonEntityDescription(
        key="identify",
        name="Identify",
        device_class=ButtonDeviceClass.IDENTIFY,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:flash",
    ),
    LevitonButtonEntityDescription(
        key="silence_buzzer",
        name="Silence Audible Alert",
        icon="mdi:volume-off",
        is_supported=lambda device: device.is_gfci,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LevitonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Leviton Decora Smart Wi-Fi button entity based on a config entry."""
    entry = config_entry.runtime_data
    conf_residences = entry.residences
    conf_devices = entry.devices
    coordinator = entry.coordinator
    entities: list[LevitonButtonEntity] = []

    for residence in coordinator.data.residences:
        if residence.id in conf_residences:
            entities.extend(
                LevitonButtonEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    residence_id=residence.id,
                    activity_id=activity.id,
                    entity_description=LevitonButtonEntityDescription(
                        key="activity",
                        name=None,
                    ),
                )
                for activity in residence.activities
            )
            for device in residence.devices:
                if device.id in conf_devices:
                    entities.extend(
                        LevitonButtonEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            residence_id=residence.id,
                            device_id=device.id,
                            button_id=button.id,
                            entity_description=LevitonButtonEntityDescription(
                                key="button",
                                name=None,
                            ),
                        )
                        for button in device.buttons
                        if device.is_controller
                    )
                    entities.extend(
                        LevitonButtonEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            residence_id=residence.id,
                            device_id=device.id,
                            entity_description=description,
                        )
                        for description in BUTTON_DESCRIPTIONS
                        if (
                            hasattr(device, description.key)
                            and description.is_supported(device)
                        )
                    )

    async_add_entities(entities)


class LevitonButtonEntity(ButtonEntity, LevitonEntity):
    """Representation of a Leviton Decora Smart Wi-Fi button entity."""

    entity_description: LevitonButtonEntityDescription

    @override
    def press(self) -> None:
        """Press the button."""
        if self.activity is not None:
            self.activity.execute()
        elif self.button is not None:
            self.button.press()
        else:
            getattr(self.device, self.entity_description.key)()

    @override
    async def async_press(self) -> None:
        """Press the button."""
        await super().async_press()
        await self.coordinator.async_request_refresh()
