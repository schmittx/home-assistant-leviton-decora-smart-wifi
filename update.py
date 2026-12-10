"""Support for Leviton Decora Smart Wi-Fi update entities."""

from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityDescription,
    UpdateEntityFeature,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import LevitonConfigEntry
from .entity import LevitonEntity


@dataclass(frozen=True)
class LevitonUpdateEntityDescription(UpdateEntityDescription):
    """Class to describe a Leviton Decora Smart Wi-Fi update entity."""

    device_class: UpdateDeviceClass | None = UpdateDeviceClass.FIRMWARE
    entity_category: EntityCategory | None = EntityCategory.CONFIG


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LevitonConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up an Leviton Decora Smart Wi-Fi update entity based on a config entry."""
    entry = config_entry.runtime_data
    conf_residences = entry.residences
    conf_devices = entry.devices
    coordinator = entry.coordinator
    entities: list[LevitonUpdateEntity] = []

    for residence in coordinator.data.residences:
        if residence.id in conf_residences:
            entities.extend(
                LevitonUpdateEntity(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    residence_id=residence.id,
                    device_id=device.id,
                    entity_description=LevitonUpdateEntityDescription(
                        key="update",
                        name="Firmware",
                    ),
                )
                for device in residence.devices
                if device.id in conf_devices
            )

    async_add_entities(entities)


class LevitonUpdateEntity(UpdateEntity, LevitonEntity):
    """Representation of an Leviton Decora Smart Wi-Fi update entity."""

    entity_description: LevitonUpdateEntityDescription

    @property
    @override
    def installed_version(self) -> str | None:
        """Version installed and in use."""
        if self.device is not None:
            return self.device.version
        return None

    @property
    @override
    def latest_version(self) -> str | None:
        """Latest version available for install."""
        if self.device is not None:
            return self.device.update_version
        return None

    @property
    @override
    def release_summary(self) -> str | None:
        """Summary of the release notes or changelog.

        This is not suitable for long changelogs, but merely suitable
        for a short excerpt update description of max 255 characters.
        """
        if self.firmware is not None and self.latest_version == self.firmware.version:
            return (
                self.firmware.notes.replace("~", "-") if self.firmware.notes else None
            )
        return None

    @override
    def release_notes(self) -> str | None:
        """Return full release notes.

        This is suitable for a long changelog that does not fit in the release_summary property.
        The returned string can contain markdown.
        """
        return self.release_summary

    @property
    @override
    def release_url(self) -> str | None:
        """URL to the full release notes of the latest version available."""
        if self.firmware is not None:
            return self.firmware.release_url
        return None

    @property
    @override
    def supported_features(self) -> UpdateEntityFeature:
        """Flag supported features."""
        return UpdateEntityFeature.INSTALL

    @override
    def install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        """Install an update.

        Version can be specified to install a specific version. When `None`, the
        latest version needs to be installed.

        The backup parameter indicates a backup should be taken before
        installing the update.
        """
        if self.device is not None:
            self.device.apply_update()
