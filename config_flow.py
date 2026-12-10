"""Adds config flow for Leviton Decora Smart Wi-Fi integration."""

from collections.abc import Mapping
import logging
from types import MappingProxyType
from typing import Any, cast, override

import probatio

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import (
    CONF_CODE,
    CONF_EMAIL,
    CONF_ID,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    UnitOfTime,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import LevitonAPI, LevitonData, LevitonException
from .api.const import LoginResult as LevitonLoginResult
from .const import (
    CONF_DEVICES,
    CONF_LOGIN_RESPONSE,
    CONF_RESIDENCES,
    CONF_SAVE_RESPONSES,
    CONF_TIMEOUT,
    DEFAULT_SAVE_RESPONSES,
    DOMAIN,
    ScanInterval,
    Timeout,
)

_LOGGER = logging.getLogger(__name__)


class LevitonConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Leviton Decora Smart Wi-Fi integration."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialize."""
        self.api: LevitonAPI = LevitonAPI()
        self.index = 0
        self.response: LevitonData = LevitonData()
        self.user_input: dict[str, Any] = {}

    @property
    def config_title(self) -> str:
        """Return the config title."""
        return cast(str, self.user_input[CONF_NAME])

    async def async_finish_login(self, errors: dict[str, str]) -> ConfigFlowResult:
        """Async finish login."""
        await self.async_set_unique_id(self.api.user_id)

        if self.source == config_entries.SOURCE_REAUTH:
            self._abort_if_unique_id_mismatch(reason="wrong_account")
            reauth_entry = self._get_reauth_entry()
            data = {
                **reauth_entry.data,
                CONF_TOKEN: self.api.authorization,
                CONF_PASSWORD: self.user_input[CONF_PASSWORD],
            }
            if self.api.login_response is not None:
                data[CONF_LOGIN_RESPONSE] = self.api.login_response
            if code := self.user_input.get(CONF_CODE):
                data[CONF_CODE] = code
            else:
                data.pop(CONF_CODE, None)
            return self.async_update_reload_and_abort(reauth_entry, data=data)

        self._abort_if_unique_id_configured()

        try:
            self.response = await self.hass.async_add_executor_job(self.api.update)
        except LevitonException:
            errors["base"] = "update_failed"

        self.user_input[CONF_ID] = self.api.user_id
        self.user_input[CONF_NAME] = self.api.user_name
        self.user_input[CONF_TOKEN] = self.api.authorization
        if self.api.login_response is not None:
            self.user_input[CONF_LOGIN_RESPONSE] = self.api.login_response

        return await self.async_step_residences()

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Async step user."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.user_input[CONF_EMAIL] = user_input[CONF_EMAIL]
            self.user_input[CONF_PASSWORD] = user_input[CONF_PASSWORD]
            self.api = LevitonAPI()

            result = await self.hass.async_add_executor_job(
                self.api.login,
                self.user_input[CONF_EMAIL],
                self.user_input[CONF_PASSWORD],
            )

            if result == LevitonLoginResult.CODE_REQUIRED:
                _LOGGER.debug("Two factor authentication is required for the account")
                return await self.async_step_authenticate()
            if result == LevitonLoginResult.SUCCESS:
                _LOGGER.debug("Login successful")
                return await self.async_finish_login(errors)
            errors["base"] = f"login_{result}"

        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_EMAIL): TextSelector(
                        TextSelectorConfig(
                            type=TextSelectorType.EMAIL,
                        )
                    ),
                    probatio.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(
                            type=TextSelectorType.PASSWORD,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_authenticate(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Async step authenticate."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.user_input[CONF_CODE] = user_input[CONF_CODE]
            self.api = LevitonAPI()

            result = await self.hass.async_add_executor_job(
                self.api.login,
                self.user_input[CONF_EMAIL],
                self.user_input[CONF_PASSWORD],
                self.user_input[CONF_CODE],
            )

            if result == LevitonLoginResult.SUCCESS:
                _LOGGER.debug("Login successful")
                return await self.async_finish_login(errors)
            errors["base"] = f"login_{result}"

        return self.async_show_form(
            step_id="authenticate",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_CODE): TextSelector(
                        TextSelectorConfig(
                            type=TextSelectorType.TEXT,
                        )
                    ),
                }
            ),
            description_placeholders={"email": self.user_input[CONF_EMAIL]},
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Async step reauth."""
        self.user_input[CONF_EMAIL] = entry_data[CONF_EMAIL]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Async step reauth confirm."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.user_input[CONF_PASSWORD] = user_input[CONF_PASSWORD]
            self.user_input.pop(CONF_CODE, None)
            self.api = LevitonAPI()

            result = await self.hass.async_add_executor_job(
                self.api.login,
                self.user_input[CONF_EMAIL],
                self.user_input[CONF_PASSWORD],
            )

            if result == LevitonLoginResult.CODE_REQUIRED:
                _LOGGER.debug("Two factor authentication is required for the account")
                return await self.async_step_authenticate()
            if result == LevitonLoginResult.SUCCESS:
                _LOGGER.debug("Login successful")
                return await self.async_finish_login(errors)
            errors["base"] = f"login_{result}"

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(
                            type=TextSelectorType.PASSWORD,
                        )
                    ),
                }
            ),
            description_placeholders={"email": self.user_input[CONF_EMAIL]},
            errors=errors,
        )

    async def async_step_residences(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Async step residences."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.user_input[CONF_RESIDENCES] = []

            for residence in self.response.residences:
                if residence.name_location in user_input[CONF_RESIDENCES]:
                    self.user_input[CONF_RESIDENCES].append(residence.id)

            return await self.async_step_devices()

        residence_names = [
            residence.name_location for residence in self.response.residences
        ]

        if not residence_names:
            return await self.async_step_devices()

        return self.async_show_form(
            step_id="residences",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_RESIDENCES, default=residence_names
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=residence_names,
                            multiple=True,
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=True,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_devices(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Async step devices."""
        errors: dict[str, str] = {}

        if user_input is not None:
            if not self.user_input.get(CONF_DEVICES):
                self.user_input[CONF_DEVICES] = []

            target_residence = self.user_input[CONF_RESIDENCES][self.index]
            for residence in self.response.residences:
                if residence.id == target_residence:
                    for device in residence.devices:
                        if device.name in user_input[CONF_DEVICES]:
                            self.user_input[CONF_DEVICES].append(device.id)
                    self.index += 1

        if self.index == len(self.user_input[CONF_RESIDENCES]):
            self.index = 0
            return await self.async_step_advanced()

        device_names: list[str] = []
        for residence in self.response.residences:
            if residence.id == self.user_input[CONF_RESIDENCES][self.index]:
                device_names = [
                    device.name
                    for device in residence.devices
                    if device.is_supported and device.name
                ]

        if not device_names:
            self.index += 1
            return await self.async_step_devices()

        return self.async_show_form(
            step_id="devices",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_DEVICES, default=device_names
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=device_names,
                            multiple=True,
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=True,
                        )
                    ),
                }
            ),
            description_placeholders={"residence_name": residence.name_location},
            errors=errors,
        )

    async def async_step_advanced(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        if user_input is not None:
            self.user_input[CONF_SAVE_RESPONSES] = user_input[CONF_SAVE_RESPONSES]
            self.user_input[CONF_SCAN_INTERVAL] = user_input[CONF_SCAN_INTERVAL]
            self.user_input[CONF_TIMEOUT] = user_input[CONF_TIMEOUT]
            return self.async_create_entry(
                title=self.config_title, data=self.user_input
            )

        return self.async_show_form(
            step_id="advanced",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_SAVE_RESPONSES, default=DEFAULT_SAVE_RESPONSES
                    ): BooleanSelector(),
                    probatio.Optional(
                        CONF_SCAN_INTERVAL, default=ScanInterval.DEFAULT
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=ScanInterval.MIN,
                            max=ScanInterval.MAX,
                            step=ScanInterval.STEP,
                            unit_of_measurement=UnitOfTime.MINUTES,
                        )
                    ),
                    probatio.Optional(
                        CONF_TIMEOUT, default=Timeout.DEFAULT
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=Timeout.MIN,
                            max=Timeout.MAX,
                            step=Timeout.STEP,
                            unit_of_measurement=UnitOfTime.SECONDS,
                        )
                    ),
                }
            ),
            last_step=True,
        )

    @staticmethod
    @callback
    @override
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Leviton Decora Smart Wi-Fi options callback."""
        return LevitonOptionsFlowHandler()


class LevitonOptionsFlowHandler(config_entries.OptionsFlow):
    """Config flow options for Leviton Decora Smart Wi-Fi."""

    def __init__(self) -> None:
        """Initialize Leviton Decora Smart Wi-Fi options flow."""
        self.api = LevitonAPI()
        self.index = 0
        self.response: LevitonData = LevitonData()
        self.user_input: dict[str, Any] = {}

    @property
    def data(self) -> MappingProxyType[str, Any]:
        """Return the data from a config entry."""
        return self.config_entry.data

    @property
    def options(self) -> MappingProxyType[str, Any]:
        """Return the options from a config entry."""
        return self.config_entry.options

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        self.api = self.config_entry.runtime_data.api
        try:
            self.response = await self.hass.async_add_executor_job(self.api.update)
        except LevitonException:
            return self.async_abort(reason="update_failed")
        return await self.async_step_residences()

    async def async_step_residences(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        if user_input is not None:
            self.user_input[CONF_RESIDENCES] = [
                residence.id
                for residence in self.response.residences
                if residence.name_location in user_input[CONF_RESIDENCES]
            ]
            return await self.async_step_devices()

        conf_residences = [
            residence.name_location
            for residence in self.response.residences
            if residence.id
            in self.options.get(CONF_RESIDENCES, self.data[CONF_RESIDENCES])
        ]
        residence_names = [
            residence.name_location for residence in self.response.residences
        ]

        return self.async_show_form(
            step_id="residences",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_RESIDENCES, default=conf_residences
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=residence_names,
                            multiple=True,
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=True,
                        )
                    ),
                }
            ),
        )

    async def async_step_devices(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        if user_input is not None:
            target_residence = self.user_input[CONF_RESIDENCES][self.index]
            for residence in self.response.residences:
                if residence.id == target_residence:
                    self.user_input[CONF_DEVICES].extend(
                        [
                            device.id
                            for device in residence.devices
                            if device.name in user_input[CONF_DEVICES]
                        ]
                    )
                    self.index += 1

        if self.index == len(self.user_input[CONF_RESIDENCES]):
            return await self.async_step_advanced()
        if self.index == 0:
            self.user_input[CONF_DEVICES] = []

        conf_devices: list[str] = []
        device_names: list[str] = []
        for residence in self.response.residences:
            if residence.id == self.user_input[CONF_RESIDENCES][self.index]:
                conf_devices = [
                    device.name
                    for device in residence.devices
                    if device.name
                    and device.id
                    in self.options.get(CONF_DEVICES, self.data[CONF_DEVICES])
                ]
                device_names = [
                    device.name
                    for device in residence.devices
                    if device.is_supported and device.name
                ]

        return self.async_show_form(
            step_id="devices",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_DEVICES, default=conf_devices
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=device_names,
                            multiple=True,
                            mode=SelectSelectorMode.DROPDOWN,
                            sort=True,
                        )
                    ),
                }
            ),
            description_placeholders={"residence_name": residence.name_location},
        )

    async def async_step_advanced(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        if user_input is not None:
            self.user_input[CONF_SAVE_RESPONSES] = user_input[CONF_SAVE_RESPONSES]
            self.user_input[CONF_SCAN_INTERVAL] = user_input[CONF_SCAN_INTERVAL]
            self.user_input[CONF_TIMEOUT] = user_input[CONF_TIMEOUT]
            return self.async_create_entry(title="", data=self.user_input)

        conf_save_responses = self.options.get(
            CONF_SAVE_RESPONSES,
            self.data.get(CONF_SAVE_RESPONSES, DEFAULT_SAVE_RESPONSES),
        )
        conf_scan_interval = self.options.get(
            CONF_SCAN_INTERVAL, self.data.get(CONF_SCAN_INTERVAL, ScanInterval.DEFAULT)
        )
        conf_timeout = self.options.get(
            CONF_TIMEOUT, self.data.get(CONF_TIMEOUT, Timeout.DEFAULT)
        )

        return self.async_show_form(
            step_id="advanced",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_SAVE_RESPONSES, default=conf_save_responses
                    ): BooleanSelector(),
                    probatio.Optional(
                        CONF_SCAN_INTERVAL, default=conf_scan_interval
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=ScanInterval.MIN,
                            max=ScanInterval.MAX,
                            step=ScanInterval.STEP,
                            unit_of_measurement=UnitOfTime.MINUTES,
                        )
                    ),
                    probatio.Optional(
                        CONF_TIMEOUT, default=conf_timeout
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=Timeout.MIN,
                            max=Timeout.MAX,
                            step=Timeout.STEP,
                            unit_of_measurement=UnitOfTime.SECONDS,
                        )
                    ),
                }
            ),
            last_step=True,
        )
