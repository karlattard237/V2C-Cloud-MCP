"""Async HTTP client for the V2C Cloud REST API.

Every public method corresponds to one endpoint documented in the project
brief. All calls attach the `apikey` header and a `deviceId` query parameter
(except `/device/list`, which is account-scoped).
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger("trydan")


DYNAMIC_MODE_LABELS: dict[int, str] = {
    0: "Timed Power",
    1: "Timed Power Disabled (full power)",
    2: "Exclusive Mode (min power)",
    3: "Min Power Mode (solar only)",
    4: "Grid + PV",
    5: "Stop Mode",
}

# Human-friendly aliases mapped to the integer value /device/dynamic expects.
POWER_MODE_MAP: dict[str, int] = {
    "timed": 0,
    "full": 1,
    "full_power": 1,
    "exclusive": 2,
    "min_power": 2,
    "solar_only": 3,
    "solar": 3,
    "solar_grid": 4,
    "grid_pv": 4,
    "stop": 5,
}

DAILY_RATE_LIMIT = 1000
RATE_LIMIT_WARN_AT = 900


class TrydanError(Exception):
    """Raised for any error that should surface to the MCP caller."""


class TrydanClient:
    def __init__(
        self,
        api_key: str,
        device_id: str | None,
        base_url: str = "https://v2c.cloud/kong/v2c_service",
    ) -> None:
        self.api_key = api_key
        self.default_device_id = device_id
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"apikey": api_key},
            timeout=30.0,
        )
        self.call_count = 0
        self._rate_limit_warned = False

    async def close(self) -> None:
        await self._client.aclose()

    def _device(self, device_id: str | None) -> str:
        dev = device_id or self.default_device_id
        if not dev:
            raise TrydanError(
                "No device ID configured. Call the `list_devices` tool to "
                "find one, then set V2C_DEVICE_ID in your .env file."
            )
        return dev

    async def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any],
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        self.call_count += 1
        if self.call_count >= RATE_LIMIT_WARN_AT and not self._rate_limit_warned:
            logger.warning(
                "Approaching V2C daily rate limit: %s / %s calls this session",
                self.call_count,
                DAILY_RATE_LIMIT,
            )
            self._rate_limit_warned = True

        logger.info(
            "-> %s %s params=%s body=%s (session call #%s)",
            method,
            path,
            params,
            json_body,
            self.call_count,
        )

        try:
            resp = await self._client.request(
                method, path, params=params, json=json_body
            )
        except httpx.TimeoutException as exc:
            logger.error("Timeout: %s", exc)
            raise TrydanError(
                "V2C Cloud did not respond in time. Check your internet "
                "connection and try again."
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("HTTP error: %s", exc)
            raise TrydanError(f"Network error talking to V2C Cloud: {exc}") from exc

        logger.info("<- %s %s", resp.status_code, resp.text[:500])

        if resp.status_code == 401:
            raise TrydanError(
                "Authentication failed (HTTP 401). Your V2C_API_KEY is "
                "missing, expired, or wrong — regenerate one at v2c.cloud."
            )
        if resp.status_code == 403:
            raise TrydanError(
                "Forbidden (HTTP 403). The API key is valid but doesn't "
                "have access to this device."
            )
        if resp.status_code == 404:
            raise TrydanError(
                "Not found (HTTP 404). Double-check the device ID — you can "
                "list all paired devices with the `list_devices` tool."
            )
        if resp.status_code == 429:
            raise TrydanError(
                "Rate limit exceeded (HTTP 429). V2C Cloud caps usage at "
                f"{DAILY_RATE_LIMIT} calls/day. Wait a while before retrying."
            )
        if resp.status_code >= 400:
            raise TrydanError(
                f"V2C Cloud returned HTTP {resp.status_code}: {resp.text.strip() or '(empty body)'}"
            )

        if not resp.text:
            return None
        try:
            return resp.json()
        except ValueError:
            return resp.text

    async def get_status(self, device_id: str | None = None) -> dict[str, Any]:
        data = await self._request(
            "POST",
            "/device/currentstatecharge",
            {"deviceId": self._device(device_id)},
        )
        if not isinstance(data, dict):
            raise TrydanError(
                f"Unexpected currentstatecharge response shape: {type(data).__name__}"
            )
        return data

    async def start_charge(self, device_id: str | None = None) -> Any:
        return await self._request(
            "POST",
            "/device/startcharge",
            {"deviceId": self._device(device_id)},
        )

    async def pause_charge(self, device_id: str | None = None) -> Any:
        return await self._request(
            "POST",
            "/device/pausecharge",
            {"deviceId": self._device(device_id)},
        )

    async def set_intensity(self, amps: int, device_id: str | None = None) -> Any:
        return await self._request(
            "POST",
            "/device/intensity",
            {"deviceId": self._device(device_id), "value": amps},
        )

    async def set_dynamic(self, mode: int, device_id: str | None = None) -> Any:
        return await self._request(
            "POST",
            "/device/dynamic",
            {"deviceId": self._device(device_id), "value": mode},
        )

    async def set_min_intensity(
        self, amps: int, device_id: str | None = None
    ) -> Any:
        return await self._request(
            "POST",
            "/device/min_car_int",
            {"deviceId": self._device(device_id), "value": amps},
        )

    async def charger_until_energy(
        self, kwh: float, device_id: str | None = None
    ) -> Any:
        return await self._request(
            "POST",
            "/device/charger_until_energy",
            {"deviceId": self._device(device_id), "value": kwh},
        )

    async def charger_until_minutes(
        self, minutes: int, device_id: str | None = None
    ) -> Any:
        return await self._request(
            "POST",
            "/device/charger_until_minutes",
            {"deviceId": self._device(device_id), "value": minutes},
        )

    async def list_devices(self) -> Any:
        return await self._request("GET", "/pairings/me", {})

    async def set_timer(
        self,
        timer_id: int,
        time_start: str,
        time_end: str,
        days_of_week: str,
        device_id: str | None = None,
    ) -> Any:
        return await self._request(
            "POST",
            "/device/timer",
            {"deviceId": self._device(device_id), "timerId": timer_id},
            json_body={
                "timeStart": time_start,
                "timeEnd": time_end,
                "daysOfWeek": days_of_week,
            },
        )

    async def start_charge_minutes(
        self, minutes: int, device_id: str | None = None
    ) -> Any:
        return await self._request(
            "POST",
            "/device/startchargeminutes",
            {"deviceId": self._device(device_id), "value": minutes},
        )

    async def start_charge_kw(
        self, kw: float, device_id: str | None = None
    ) -> Any:
        return await self._request(
            "POST",
            "/device/startchargekw",
            {"deviceId": self._device(device_id), "value": kw},
        )

    async def set_locked(self, value: int, device_id: str | None = None) -> Any:
        return await self._request(
            "POST",
            "/device/locked",
            {"deviceId": self._device(device_id), "value": value},
        )

    async def set_pv_mode(self, mode: int, device_id: str | None = None) -> Any:
        return await self._request(
            "POST",
            "/device/chargefvmode",
            {"deviceId": self._device(device_id), "value": mode},
        )

    async def get_statistics(self, device_id: str | None = None) -> Any:
        return await self._request(
            "GET",
            "/stadistic/device",
            {"deviceId": self._device(device_id)},
        )

    async def get_reported(self, device_id: str | None = None) -> Any:
        return await self._request(
            "GET",
            "/device/reported",
            {"deviceId": self._device(device_id)},
        )

    async def reboot(self, device_id: str | None = None) -> Any:
        return await self._request(
            "POST",
            "/device/reboot",
            {"deviceId": self._device(device_id)},
        )
