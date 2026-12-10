"""Leviton API."""

from http import HTTPMethod
from typing import TYPE_CHECKING

from .models import SceneData

if TYPE_CHECKING:
    from . import LevitonAPI
    from .room import Room


class Scene:
    """Scene."""

    def __init__(self, api: LevitonAPI, room: Room, data: SceneData) -> None:
        """Initialize."""
        self.api = api
        self.room = room
        self.data = data

    @property
    def name(self) -> str | None:
        """Name."""
        return self.data.get("name")

    @property
    def id(self) -> int | None:
        """ID."""
        return self.data.get("id")

    def execute(self) -> None:
        """Execute."""
        self.api.call(
            method=HTTPMethod.POST,
            url="residentialscenes/execute",
            params={"id": self.id},
        )
