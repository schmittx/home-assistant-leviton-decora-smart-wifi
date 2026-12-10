"""Support for Leviton Decora Smart Wi-Fi scene entities."""

from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.scene import Scene
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LevitonConfigEntry
from .entity import LevitonEntity


@dataclass(frozen=True)
class LevitonSceneEntityDescription(EntityDescription):
    """Class to describe a Leviton Decora Smart Wi-Fi scene entity."""


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LevitonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Leviton Decora Smart Wi-Fi scene entity based on a config entry."""
    entry = config_entry.runtime_data
    conf_residences = entry.residences
    coordinator = entry.coordinator
    entities: list[LevitonSceneEntity] = []

    for residence in coordinator.data.residences:
        if residence.id in conf_residences:
            for room in residence.rooms:
                entities.extend(
                    LevitonSceneEntity(
                        coordinator=coordinator,
                        config_entry=config_entry,
                        residence_id=residence.id,
                        room_id=room.id,
                        scene_id=scene.id,
                        entity_description=LevitonSceneEntityDescription(
                            key="scene",
                            entity_category=EntityCategory.CONFIG,
                            name=None,
                        ),
                    )
                    for scene in room.scenes
                )

    async_add_entities(entities)


class LevitonSceneEntity(Scene, LevitonEntity):
    """Representation of a Leviton Decora Smart Wi-Fi scene entity."""

    entity_description: LevitonSceneEntityDescription

    @override
    def activate(self, **kwargs: Any) -> None:
        """Activate scene. Try to get entities into requested state."""
        if self.scene is not None:
            self.scene.execute()

    @override
    async def async_activate(self, **kwargs: Any) -> None:
        """Activate scene. Try to get entities into requested state."""
        await super().async_activate()
        await self.coordinator.async_request_refresh()
