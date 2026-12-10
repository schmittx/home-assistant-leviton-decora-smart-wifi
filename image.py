"""Support for Leviton Decora Smart Wi-Fi image entities."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, override

from homeassistant.components.image import ImageEntity, ImageEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import LevitonConfigEntry, LevitonDataUpdateCoordinator
from .entity import LevitonEntity


@dataclass(frozen=True)
class LevitonImageEntityDescription(ImageEntityDescription):
    """Class to describe a Leviton image entity."""

    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC
    is_supported: Callable[[Any], bool] = lambda device: device.is_matter_capable


IMAGE_DESCRIPTIONS: list[LevitonImageEntityDescription] = [
    LevitonImageEntityDescription(
        key="matter_qr_code",
        name="Matter Pairing Code",
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LevitonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Leviton image entity based on a config entry."""
    entry = config_entry.runtime_data
    conf_residences = entry.residences
    conf_devices = entry.devices
    coordinator = entry.coordinator
    entities: list[LevitonImageEntity] = []

    for residence in coordinator.data.residences:
        if residence.id in conf_residences:
            for device in residence.devices:
                if device.id in conf_devices:
                    entities.extend(
                        LevitonImageEntity(
                            coordinator=coordinator,
                            config_entry=config_entry,
                            residence_id=residence.id,
                            device_id=device.id,
                            entity_description=description,
                            hass=hass,
                        )
                        for description in IMAGE_DESCRIPTIONS
                        if (
                            hasattr(device, description.key)
                            and description.is_supported(device)
                        )
                    )

    async_add_entities(entities)


class LevitonImageEntity(LevitonEntity, ImageEntity):
    """Representation of a Leviton image entity."""

    _attr_content_type = "image/png"
    entity_description: LevitonImageEntityDescription

    def __init__(
        self,
        coordinator: LevitonDataUpdateCoordinator,
        config_entry: LevitonConfigEntry,
        residence_id: int,
        device_id: int,
        entity_description: LevitonImageEntityDescription,
        hass: HomeAssistant,
    ) -> None:
        """Initialize device."""
        super().__init__(
            coordinator=coordinator,
            config_entry=config_entry,
            residence_id=residence_id,
            device_id=device_id,
            entity_description=entity_description,
        )
        ImageEntity.__init__(self, hass)
        self._current_image: bytes | None = None

    @property
    @override
    def image_last_updated(self) -> datetime | None:
        """The time when the image was last updated."""
        if self._current_image != getattr(self.device, self.entity_description.key):
            self._attr_image_last_updated = dt_util.utcnow()
        return self._attr_image_last_updated

    @override
    async def async_added_to_hass(self) -> None:
        """Fetch and set initial data and state."""
        await super().async_added_to_hass()
        self._current_image = getattr(self.device, self.entity_description.key)
        self._attr_image_last_updated = dt_util.utcnow()

    @override
    def image(self) -> bytes | None:
        """Return bytes of image."""
        self._current_image = getattr(self.device, self.entity_description.key)
        return self._current_image
