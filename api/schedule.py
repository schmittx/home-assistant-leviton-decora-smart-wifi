"""Leviton API."""

from http import HTTPMethod
from typing import TYPE_CHECKING

from .models import ScheduleData

if TYPE_CHECKING:
    from . import LevitonAPI
    from .residence import Residence


class Schedule:
    """Schedule."""

    def __init__(
        self, api: LevitonAPI, residence: Residence, data: ScheduleData
    ) -> None:
        """Initialize."""
        self.api = api
        self.residence = residence
        self.data = data

    @property
    def name(self) -> str | None:
        """Name."""
        return self.data.get("name")

    @property
    def disabled(self) -> bool | None:
        """Disabled."""
        return self.data.get("disabled")

    @property
    def enabled(self) -> bool:
        """Disabled."""
        return not bool(self.disabled)

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self.api.call(
            method=HTTPMethod.PUT,
            url=f"residentialschedules/{self.id}",
            json={"disabled": bool(not value)},
        )

    def enable(self) -> None:
        """Enable."""
        self.enabled = True

    def disable(self) -> None:
        """Disable."""
        self.enabled = False

    @property
    def residence_id(self) -> int | None:
        """Residence ID."""
        return self.data.get("residenceId")

    @property
    def id(self) -> int | None:
        """ID."""
        return self.data.get("id")
