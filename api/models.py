"""Leviton API response types.

Fields mirror the JSON the My Leviton cloud returns. They are total=False
because the API omits keys that do not apply to a device or account.
"""

from typing import TypedDict


class ActivityData(TypedDict, total=False):
    """Residential activity."""

    id: int
    isButtonActivity: bool
    name: str
    onAwayId: int | None
    onHomeId: int | None


class ParameterData(TypedDict, total=False):
    """Button action parameter."""

    parameterValue: int


class ActionData(TypedDict, total=False):
    """Button action."""

    parameters: list[ParameterData]


class ButtonData(TypedDict, total=False):
    """Controller button."""

    configurationType: str
    id: int
    iotButtonActions: list[ActionData]
    number: int
    text: str


class DeviceData(TypedDict, total=False):
    """IoT switch."""

    autoOffTime: int
    brightness: int
    canSetLevel: bool
    connected: bool
    created: str
    dimLED: int
    downloaded: str
    enableBuzzer: bool
    fadeOffTime: int
    fadeOnTime: int
    fault: str
    id: int
    iotBridgeId: int
    iotBridgeSerial: str
    iotButtons: list[ButtonData]
    isRandomEnabled: bool
    lastUpdated: str
    lightEnable: bool
    loadType: int
    localIP: str
    mac: str
    manufacturer: str
    matterManualCode: str
    matterQRCode: str
    maxLevel: int
    minLevel: int
    model: str
    motionAmbientThr: int
    motionDisable: bool
    motionDisableTime: int
    motionLED: bool
    motionMode: int
    motionNightLevel: int
    motionNightMode: int
    motionOccupied: bool
    motionTimeout: int
    name: str
    otaStatus: int
    power: str
    presetLevel: int
    residenceId: int
    residentialRoomId: int
    reversePhase: bool
    rssi: int
    serial: str
    smartBulbModeEnabled: bool
    statusLED: int
    triacOff: int
    version: str


class FirmwareData(TypedDict, total=False):
    """Firmware release."""

    enabled: bool
    lcsAppId: str
    model: str
    notes: str
    version: str


class SceneData(TypedDict, total=False):
    """Residential scene."""

    id: int
    name: str


class RoomData(TypedDict, total=False):
    """Residential room."""

    allConnected: bool
    id: int
    name: str
    power: str
    residenceId: int
    residentialScenes: list[SceneData]


class ScheduleData(TypedDict, total=False):
    """Residential schedule."""

    disabled: bool
    id: int
    name: str
    residenceId: int


class GeoPointData(TypedDict, total=False):
    """Residence location."""

    lat: float
    lng: float


class TimezoneData(TypedDict, total=False):
    """Residence time zone."""

    id: str
    name: str


class ResidenceData(TypedDict, total=False):
    """Residence, with the related lists the client fetches alongside it."""

    activities: list[ActivityData]
    country: str
    created: str
    devices: list[DeviceData]
    energyCost: float
    geopoint: GeoPointData
    id: int
    isAutoUpdateEnabled: bool
    isOnAwayActivityEnabled: bool
    isOnHomeActivityEnabled: bool
    isRandomEnabled: bool
    lastUpdated: str
    locality: str
    name: str
    nightModeBegin: int
    nightModeEnd: int
    postcode: str
    region: str
    residentialAccountId: int
    rooms: list[RoomData]
    schedules: list[ScheduleData]
    status: str
    street: str
    timezone: TimezoneData
