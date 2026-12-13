"""Leviton API."""

from collections.abc import Callable
from http import HTTPMethod
import json
import logging
from pathlib import Path
from typing import Any, cast

import requests

from .const import API_ENDPOINT, FIRMWARE_APP_MAP, FirmwareAppID, LoginResult
from .firmware import Firmware
from .models import FirmwareData, ResidenceData
from .residence import Residence

_LOGGER = logging.getLogger(__name__)

# (connect, read) seconds applied to every request. Without a timeout a hung
# connection blocks the whole update cycle until the coordinator gives up,
# marking every entity unavailable for a full scan interval.
REQUEST_TIMEOUT = (5, 10)


type JSONResponse = list[dict[str, Any]] | dict[str, Any] | None


class LevitonData:
    """LevitonData."""

    def __init__(
        self,
        residences: list[Residence] | None = None,
        firmware: dict[str, Firmware] | None = None,
    ) -> None:
        """Initialize."""
        self.residences = residences if residences is not None else []
        self.firmware = firmware if firmware is not None else {}


class LevitonException(Exception):
    """LevitonException."""

    def __init__(self, status_code: int, name: str, message: str) -> None:
        """Initialize."""
        super().__init__()
        self.status_code = status_code
        self.name = name
        self.message = message
        _LOGGER.error(
            "\n- LevitonException\n- Status: %s\n- Name: %s\n- Message: %s",
            self.status_code,
            self.name,
            self.message,
        )


class LevitonAuthError(LevitonException):
    """Raised when the token is rejected and re-login is not possible.

    With two factor authentication the stored code is single use, so the
    re-login that follows an expired token always fails. Retrying it only
    counts toward the "too many failed attempts" lockout.
    """

    def __init__(self, result: LoginResult | None = None) -> None:
        """Initialize."""
        self.result = result
        super().__init__(
            status_code=401,
            name="AuthenticationFailed",
            message=(
                f"Re-login failed: {result}"
                if result
                else "Token rejected and no credentials stored"
            ),
        )


class LevitonAPI:
    """LevitonAPI."""

    def __init__(
        self,
        authorization: str | None = None,
        save_location: str | None = None,
        user_id: str | None = None,
        credentials: dict[str, Any] | None = None,
    ) -> None:
        """Initialize."""
        self.authorization = authorization
        self.save_location = save_location
        self.user_id = user_id

        self.credentials: dict[str, Any] = credentials or {}
        self.is_logging_in: bool = False
        self.data: LevitonData = LevitonData()
        self.session = requests.Session()
        self.user_name: str | None = None
        self.login_response: dict[str, Any] | None = None

    def call(
        self,
        method: HTTPMethod,
        url: str,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> JSONResponse:
        """Call."""
        if headers is None:
            headers = {}
        _LOGGER.debug("Calling API with method: %s and URL: %s", method, url)

        # Bound every request so one slow endpoint cannot stall the batch.
        kwargs.setdefault("timeout", REQUEST_TIMEOUT)

        # Build the authorization header at send time. A retry that follows a
        # re-login must use the new token, so it cannot be baked in up front.
        def send_request() -> requests.Response:
            request_headers = dict(headers)
            if self.authorization:
                request_headers["authorization"] = self.authorization
            return self.session.request(
                method=method,
                url=f"{API_ENDPOINT}/{url}",
                headers=request_headers,
                **kwargs,
            )

        response = self.parse_response(response=self.refresh(send_request))
        self.save_response(response=response, name=url)
        return response

    def login(self, email: str, password: str, code: str | None = None) -> LoginResult:
        """Login."""
        # A rejected login is a 401 itself; is_logging_in stops refresh()
        # from treating it as an expired token.
        self.is_logging_in = True
        try:
            return self._login(email, password, code)
        finally:
            self.is_logging_in = False

    def _login(self, email: str, password: str, code: str | None) -> LoginResult:
        """Send the login request and classify the result."""
        try:
            data = {"email": email, "password": password}
            if code:
                data["code"] = code
            response = self.call(
                method=HTTPMethod.POST,
                url="person/login",
                params={"include": "user"},
                data=data,
            )
            if response and isinstance(response, dict):
                self.authorization = response["id"]
                self.user_id = response["user"]["id"]
                self.user_name = "{} {}".format(
                    response["user"]["firstName"],
                    response["user"]["lastName"],
                )
                self.login_response = response
        except LevitonException as exception:
            if exception.status_code == 401 and exception.message == "Login Failed":
                return LoginResult.FAILED
            if (
                exception.status_code == 403
                and exception.message == "Too many failed attempts"
            ):
                return LoginResult.TOO_MANY_ATTEMPTS
            if (
                exception.status_code == 406
                and exception.message
                == "Insufficient Data: Person uses two factor authentication. Requires code."
            ):
                return LoginResult.CODE_REQUIRED
            if (
                exception.status_code == 408
                and exception.message == "Error: Invalid code"
            ):
                return LoginResult.CODE_INVALID
            return LoginResult.FAILED
        self.credentials = data
        return LoginResult.SUCCESS

    def decode_body(self, response: requests.Response) -> Any:
        """Decode a JSON body, returning None when the body is not JSON.

        The API intermittently answers with an HTML error page or an empty
        body. Calling json.loads on that raises JSONDecodeError, which
        aborts the whole coordinator update and marks every entity
        unavailable until the next poll.
        """
        try:
            return json.loads(response.text)
        except ValueError:
            return None

    def parse_response(self, response: requests.Response) -> JSONResponse:
        """Parse the response."""
        text = self.decode_body(response)

        if response.status_code != 200 or text is None:
            error = text.get("error", {}) if isinstance(text, dict) else {}
            raise LevitonException(
                status_code=error.get("statusCode", response.status_code),
                name=error.get("name", "InvalidResponse"),
                message=error.get(
                    "message", f"Non-JSON response: {response.text[:200]!r}"
                ),
            )

        return cast(JSONResponse, text)

    def refresh(self, function: Callable[[], requests.Response]) -> requests.Response:
        """Refresh login authorization, retrying once on a stale connection.

        Leviton's REST endpoint silently closes pooled keep-alive
        connections; the next request on a stale connection fails with
        ``ConnectionError``/``RemoteDisconnected`` and HA marks every
        coordinator-bound entity unavailable until the next cycle. Retry
        once after rotating the requests.Session so the client gets a
        fresh socket. The same retry covers read/connect timeouts, and a
        non-JSON error body is retried once before being reported.
        """
        try:
            response = function()
        except requests.exceptions.ConnectionError, requests.exceptions.Timeout:
            _LOGGER.warning(
                "Leviton REST connection dropped or timed out; retrying with"
                " fresh session"
            )
            self.session = requests.Session()
            response = function()

        if response.status_code != 200:
            text = self.decode_body(response)

            # A non-JSON error body is a transient cloud fault. Retry once
            # here rather than failing the whole update cycle.
            if text is None:
                _LOGGER.warning(
                    "Leviton returned a non-JSON body (status %s); retrying once",
                    response.status_code,
                )
                response = function()
                text = self.decode_body(response)

            error = text.get("error", {}) if isinstance(text, dict) else {}

            # Re-login on any 401. The API returns "Authorization Required"
            # rather than "Invalid Access Token", so matching on the message
            # text never fired and an expired token was reused indefinitely.
            # is_logging_in stops recursion, since login() calls call().
            if response.status_code == 401 and not self.is_logging_in:
                if not (
                    self.credentials.get("email") and self.credentials.get("password")
                ):
                    raise LevitonAuthError

                _LOGGER.debug(
                    "Leviton rejected the token (%s); re-authenticating",
                    error.get("message"),
                )
                result = self.login(
                    email=self.credentials["email"],
                    password=self.credentials["password"],
                    code=self.credentials.get("code"),
                )

                # Replaying the request with the rejected token cannot succeed,
                # and the caller would keep retrying the failed login each poll.
                if result != LoginResult.SUCCESS:
                    raise LevitonAuthError(result)

                response = function()

        return response

    def save_response(self, response: JSONResponse, name: str = "response") -> None:
        """Save the response to a file."""
        if self.save_location and response:
            if not Path(self.save_location).is_dir():
                _LOGGER.debug("Creating directory: %s", self.save_location)
                Path(self.save_location).mkdir()
            name = name.replace("/", "_").replace(".", "_")
            file_path_name = f"{self.save_location}/{name}.json"
            _LOGGER.debug("Saving response: %s", file_path_name)
            with Path(file_path_name).open(mode="w", encoding="utf-8") as file:
                json.dump(
                    obj=response,
                    fp=file,
                    indent=4,
                    default=lambda o: "not-serializable",
                    sort_keys=True,
                )

    def update(self, target_residences: list[int] | None = None) -> LevitonData:
        """Update."""
        try:
            residences = self.get_residences(target_residences)
            self.data = LevitonData(residences, self.get_firmware(residences))
        except LevitonAuthError:
            # Returning stale data here would hide the failure indefinitely.
            raise
        except LevitonException:
            return self.data
        return self.data

    def get_residences(
        self, target_residences: list[int] | None = None
    ) -> list[Residence]:
        """Get residences."""
        data: list[Residence] = []
        permissions = self.call(
            method=HTTPMethod.GET,
            url=f"person/{self.user_id}/residentialpermissions",
        )
        if not permissions or not isinstance(permissions, list):
            return data
        # A permission is granted either on a residential account or, for a
        # person invited straight to a residence, on the residence itself with
        # residentialAccountId set to null. Requesting the residences of a null
        # account answers 403, so each kind needs its own endpoint.
        residences: list[dict] = []
        for permission in permissions:
            residence_id = permission["residenceId"]
            residential_account_id = permission["residentialAccountId"]
            if residential_account_id:
                _residences = self.call(
                    method=HTTPMethod.GET,
                    url=f"residentialaccounts/{residential_account_id}/residences",
                )
                if _residences and isinstance(_residences, list):
                    residences.extend(
                        _residence
                        for _residence in _residences
                        if _residence and isinstance(_residence, dict)
                    )
            elif residence_id:
                _residence = self.call(
                    method=HTTPMethod.GET,
                    url=f"residences/{residence_id}",
                )
                if _residence and isinstance(_residence, dict):
                    residences.append(_residence)

        residences_processed: set[int] = set()
        for residence in residences:
            residence_id = residence["id"]
            if residence_id in residences_processed:
                continue
            residences_processed.add(residence_id)
            if target_residences is not None and residence_id not in target_residences:
                continue
            residence["activities"] = self.call(
                method=HTTPMethod.GET,
                url=f"residences/{residence_id}/residentialactivities",
            )
            residence["devices"] = self.call(
                method=HTTPMethod.GET,
                url=f"residences/{residence_id}/iotswitches",
                headers={"filter": json.dumps(obj={"include": ["iotButtons"]})},
            )
            residence["rooms"] = self.call(
                method=HTTPMethod.GET,
                url=f"residences/{residence_id}/residentialrooms",
                headers={"filter": json.dumps(obj={"include": ["residentialScenes"]})},
            )
            residence["schedules"] = self.call(
                method=HTTPMethod.GET,
                url=f"residences/{residence_id}/residentialschedules",
            )
            data.append(Residence(self, cast(ResidenceData, residence)))
        return data

    def get_firmware(self, residences: list[Residence]) -> dict[str, Firmware]:
        """Get firmware."""
        devices: dict[str, FirmwareAppID] = {}
        for residence in residences:
            for device in residence.devices:
                # Models missing from SUPPORTED_DEVICES have no generation.
                if (
                    device.model
                    and device.generation is not None
                    and device.model not in devices
                ):
                    devices[device.model] = FIRMWARE_APP_MAP[device.generation]

        firmware: dict[str, Firmware] = {}
        for model, app_id in devices.items():
            app_firmware = self.call(
                method=HTTPMethod.GET,
                url="lcsapps/getfirmware",
                params={
                    "appId": app_id,
                    "model": model,
                    "data": json.dumps(
                        {
                            "condensed": False,
                        }
                    ).encode("ascii"),
                },
            )
            if app_firmware and isinstance(app_firmware, list):
                firmware[model] = Firmware(cast(FirmwareData, app_firmware[0]))
        return firmware
