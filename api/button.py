"""Leviton API."""

from http import HTTPMethod
from typing import TYPE_CHECKING

from .models import ActionData, ButtonData, ParameterData

if TYPE_CHECKING:
    from . import LevitonAPI
    from .device import Device


class Button:
    """Button."""

    def __init__(self, api: LevitonAPI, device: Device, data: ButtonData) -> None:
        """Initialize."""
        self.api = api
        self.device = device
        self.data = data

    @property
    def config_type(self) -> str | None:
        """Config type."""
        return self.data.get("configurationType")

    @property
    def id(self) -> int | None:
        """ID."""
        return self.data.get("id")

    @property
    def number(self) -> int | None:
        """Number."""
        return self.data.get("number")

    @property
    def text(self) -> str | None:
        """Text."""
        return self.data.get("text")

    @property
    def actions(self) -> list[Action]:
        """Actions."""
        return [
            Action(self.api, self, action)
            for action in self.data.get("iotButtonActions", [])
        ]

    def press(self) -> None:
        """Press."""
        for action in self.actions:
            for parameter in action.parameters:
                self.api.call(
                    method=HTTPMethod.POST,
                    url="residentialactivities/execute",
                    params={"id": parameter.value},
                )


class Action:
    """Action."""

    def __init__(self, api: LevitonAPI, button: Button, data: ActionData) -> None:
        """Initialize."""
        self.api = api
        self.button = button
        self.data = data

    @property
    def parameters(self) -> list[Parameter]:
        """Parameters."""
        return [
            Parameter(self.api, self, parameter)
            for parameter in self.data.get("parameters", [])
        ]


class Parameter:
    """Parameter."""

    def __init__(self, api: LevitonAPI, action: Action, data: ParameterData) -> None:
        """Initialize."""
        self.api = api
        self.action = action
        self.data = data

    @property
    def value(self) -> int | None:
        """Value."""
        return self.data.get("parameterValue")
