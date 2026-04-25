"""MCP tool definitions for v2c-cloud-mcp.

All tools return plain human-readable strings. Errors are caught and returned
as strings too, so the MCP caller always sees a useful message instead of a
protocol-level failure.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

import config
from trydan import (
    DYNAMIC_MODE_LABELS,
    POWER_MODE_MAP,
    TrydanClient,
    TrydanError,
)

mcp = FastMCP("v2c-cloud-mcp")

_client: TrydanClient | None = None


def get_client() -> TrydanClient:
    global _client
    if _client is None:
        _client = TrydanClient(
            api_key=config.V2C_API_KEY or "",
            device_id=config.V2C_DEVICE_ID,
            base_url=config.V2C_BASE_URL,
        )
    return _client


def _yes_no(value: Any) -> str:
    if value in (1, True, "1", "true", "True"):
        return "yes"
    if value in (0, False, "0", "false", "False"):
        return "no"
    return str(value)


@mcp.tool()
async def get_status() -> str:
    """Get live data from the Trydan charger (power, energy, intensity, errors)."""
    try:
        data = await get_client().get_status()
    except TrydanError as exc:
        return f"Error: {exc}"

    lines = [
        "Trydan charger status:",
        f"  Error:           {data.get('error')}",
        f"  Charge state:    {data.get('charge_state')}",
        f"  Power:           {data.get('power')} W",
        f"  Session energy:  {data.get('energy')} kWh",
        f"  Intensity:       {data.get('intensity')} A",
        f"  Voltage:         {data.get('voltage')} V",
        f"  Phases:          {data.get('phases')}",
        f"  House power:     {data.get('house_power')} W",
        f"  Solar power:     {data.get('sun_power')} W",
        f"  Solar active:    {_yes_no(data.get('photovoltaic_on'))}",
        f"  Battery:         {data.get('battery')}",
        f"  Session time:    {data.get('seconds')} s",
    ]
    return "\n".join(lines)


@mcp.tool()
async def start_charging() -> str:
    """Start or resume charging."""
    try:
        await get_client().start_charge()
    except TrydanError as exc:
        return f"Error: {exc}"
    return "Charging started — the charger has been un-paused."


@mcp.tool()
async def stop_charging() -> str:
    """Pause / stop charging."""
    try:
        await get_client().pause_charge()
    except TrydanError as exc:
        return f"Error: {exc}"
    return "Charging paused."


@mcp.tool()
async def set_charge_current(amps: int) -> str:
    """Set the charging current in amps. Valid range: 6-32 A."""
    if not isinstance(amps, int) or not 6 <= amps <= 32:
        return f"Error: amps must be an integer between 6 and 32, got {amps!r}."
    try:
        await get_client().set_intensity(amps)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Charge current set to {amps} A."


@mcp.tool()
async def charge_for_minutes(minutes: int) -> str:
    """Charge for a fixed number of minutes and then stop automatically."""
    if not isinstance(minutes, int) or minutes <= 0:
        return f"Error: minutes must be a positive integer, got {minutes!r}."
    try:
        await get_client().charger_until_minutes(minutes)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Scheduled: charger will stop after {minutes} minute(s)."


@mcp.tool()
async def charge_until_kwh(kwh: float) -> str:
    """Charge until the session reaches the given kWh, then stop automatically."""
    try:
        kwh_val = float(kwh)
    except (TypeError, ValueError):
        return f"Error: kwh must be a number, got {kwh!r}."
    if kwh_val <= 0:
        return f"Error: kwh must be greater than 0, got {kwh_val}."
    try:
        await get_client().charger_until_energy(kwh_val)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Scheduled: charger will stop after delivering {kwh_val} kWh."


@mcp.tool()
async def set_power_mode(mode: str) -> str:
    """Set the dynamic power mode.

    Accepts: "full", "solar_only", "solar_grid", "min_power", "stop", "timed".
    """
    if not isinstance(mode, str):
        return f"Error: mode must be a string, got {type(mode).__name__}."
    key = mode.strip().lower().replace("-", "_").replace(" ", "_")
    if key not in POWER_MODE_MAP:
        valid = ", ".join(
            sorted({"full", "solar_only", "solar_grid", "min_power", "stop", "timed"})
        )
        return f"Error: unknown power mode '{mode}'. Valid options: {valid}."
    value = POWER_MODE_MAP[key]
    try:
        await get_client().set_dynamic(value)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Power mode set to {DYNAMIC_MODE_LABELS[value]} (dynamic value={value})."


@mcp.tool()
async def set_min_intensity(amps: int) -> str:
    """Set the minimum charging current the charger is allowed to draw (6-32 A)."""
    if not isinstance(amps, int) or not 6 <= amps <= 32:
        return f"Error: amps must be an integer between 6 and 32, got {amps!r}."
    try:
        await get_client().set_min_intensity(amps)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Minimum charge current set to {amps} A."


@mcp.tool()
async def get_session_summary(rate: float = 0.25) -> str:
    """Natural-language summary of the current charging session with an estimated cost.

    `rate` is the electricity price in €/kWh (default 0.25).
    """
    try:
        rate_val = float(rate)
    except (TypeError, ValueError):
        return f"Error: rate must be a number (€/kWh), got {rate!r}."

    try:
        data = await get_client().get_status()
    except TrydanError as exc:
        return f"Error: {exc}"

    def _num(v: Any) -> float:
        try:
            return float(v) if v is not None else 0.0
        except (TypeError, ValueError):
            return 0.0

    energy = _num(data.get("energy"))
    power = _num(data.get("power"))
    house = _num(data.get("house_power"))
    solar = _num(data.get("sun_power"))
    intensity = data.get("intensity")
    charge_state = data.get("charge_state")
    try:
        state_int = int(charge_state) if charge_state is not None else None
    except (TypeError, ValueError):
        state_int = None
    cost = energy * rate_val

    if state_int == 0:
        return (
            "No EV is currently connected to the Trydan charger. "
            f"(House is drawing {house:.0f} W, solar producing {solar:.0f} W.)"
        )

    if state_int == 1:
        status_line = "An EV is plugged in but not currently drawing power."
    elif state_int == 2 or power > 0:
        status_line = (
            f"An EV is plugged in and charging at {power:.0f} W ({intensity} A)."
        )
    else:
        status_line = f"Charger state: {charge_state}."

    return (
        f"{status_line} "
        f"This session it has pulled {energy:.2f} kWh — "
        f"at €{rate_val:.2f}/kWh that's roughly €{cost:.2f}. "
        f"House is using {house:.0f} W and solar is producing {solar:.0f} W."
    )


@mcp.tool()
async def list_devices() -> str:
    """List all V2C devices paired to your account (name + device ID)."""
    try:
        data = await get_client().list_devices()
    except TrydanError as exc:
        return f"Error: {exc}"

    if data is None:
        return "No devices found on this account."

    if isinstance(data, dict) and "devices" in data:
        devices = data["devices"]
    elif isinstance(data, list):
        devices = data
    elif isinstance(data, dict):
        devices = [data]
    else:
        return f"Unexpected response from /device/list: {data!r}"

    if not devices:
        return "No devices found on this account."

    lines = [f"Found {len(devices)} device(s):"]
    for d in devices:
        if isinstance(d, dict):
            did = (
                d.get("deviceId")
                or d.get("DeviceId")
                or d.get("id")
                or d.get("Id")
                or "?"
            )
            name = (
                d.get("name")
                or d.get("Name")
                or d.get("alias")
                or d.get("Alias")
                or "(unnamed)"
            )
            lines.append(f"  - {name} — ID: {did}")
        else:
            lines.append(f"  - {d}")
    return "\n".join(lines)


def _valid_hhmm(s: str) -> bool:
    if not isinstance(s, str) or len(s) != 5 or s[2] != ":":
        return False
    try:
        h, m = int(s[:2]), int(s[3:])
    except ValueError:
        return False
    return 0 <= h < 24 and 0 <= m < 60


@mcp.tool()
async def set_charging_timer(
    timerId: int,
    timeStart: str,
    timeEnd: str,
    daysOfWeek: str,
) -> str:
    """Configure the charger's native built-in timer for scheduled charging.

    `timerId` is 1-based. `timeStart` and `timeEnd` are HH:MM (24h). `daysOfWeek`
    is a string of digits 1-7 (1=Mon … 7=Sun), e.g. "1234567" for every day.
    """
    if not isinstance(timerId, int) or timerId < 1:
        return f"Error: timerId must be a positive integer (1-based), got {timerId!r}."
    if not _valid_hhmm(timeStart):
        return f"Error: timeStart must be HH:MM (24h), got {timeStart!r}."
    if not _valid_hhmm(timeEnd):
        return f"Error: timeEnd must be HH:MM (24h), got {timeEnd!r}."
    if (
        not isinstance(daysOfWeek, str)
        or not daysOfWeek
        or any(c not in "1234567" for c in daysOfWeek)
    ):
        return (
            f"Error: daysOfWeek must be a non-empty string of digits 1-7, "
            f"got {daysOfWeek!r}."
        )
    try:
        await get_client().set_timer(timerId, timeStart, timeEnd, daysOfWeek)
    except TrydanError as exc:
        return f"Error: {exc}"
    return (
        f"Timer {timerId} set: {timeStart} → {timeEnd} on days {daysOfWeek}."
    )


@mcp.tool()
async def start_charge_for_minutes(minutes: int) -> str:
    """Start charging and auto-stop after `minutes` minutes (single call)."""
    if not isinstance(minutes, int) or minutes <= 0:
        return f"Error: minutes must be a positive integer, got {minutes!r}."
    try:
        await get_client().start_charge_minutes(minutes)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Charging started — will auto-stop after {minutes} minute(s)."


@mcp.tool()
async def start_charge_until_kwh(kw: float) -> str:
    """Start charging and auto-stop once `kw` kWh have been delivered."""
    try:
        kw_val = float(kw)
    except (TypeError, ValueError):
        return f"Error: kw must be a number, got {kw!r}."
    if kw_val <= 0:
        return f"Error: kw must be greater than 0, got {kw_val}."
    try:
        await get_client().start_charge_kw(kw_val)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Charging started — will auto-stop at {kw_val} kWh delivered."


@mcp.tool()
async def lock_charger() -> str:
    """Lock the charger so it cannot start a session."""
    try:
        await get_client().set_locked(1)
    except TrydanError as exc:
        return f"Error: {exc}"
    return "Charger locked."


@mcp.tool()
async def unlock_charger() -> str:
    """Unlock the charger so sessions can start normally."""
    try:
        await get_client().set_locked(0)
    except TrydanError as exc:
        return f"Error: {exc}"
    return "Charger unlocked."


@mcp.tool()
async def toggle_dynamic_power(enabled: bool) -> str:
    """Enable (True) or disable (False) dynamic power balancing."""
    if not isinstance(enabled, bool):
        return f"Error: enabled must be a boolean, got {enabled!r}."
    value = 1 if enabled else 0
    try:
        await get_client().set_dynamic(value)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"Dynamic power {'enabled' if enabled else 'disabled'}."


@mcp.tool()
async def set_pv_mode(mode: int) -> str:
    """Set the PV charging mode.

    0 = PV + Minimum, 1 = Exclusive PV, 2 = Maximum Power.
    """
    if mode not in (0, 1, 2):
        return f"Error: mode must be 0, 1, or 2, got {mode!r}."
    labels = {0: "PV + Minimum", 1: "Exclusive PV", 2: "Maximum Power"}
    try:
        await get_client().set_pv_mode(mode)
    except TrydanError as exc:
        return f"Error: {exc}"
    return f"PV mode set to {labels[mode]} (value={mode})."


@mcp.tool()
async def get_charging_stats() -> str:
    """Get cumulative charging statistics for the device."""
    try:
        data = await get_client().get_statistics()
    except TrydanError as exc:
        return f"Error: {exc}"
    if data is None:
        return "No statistics returned."
    if not isinstance(data, dict):
        return f"Statistics: {data}"
    lines = ["Charging statistics:"]
    for key, value in data.items():
        lines.append(f"  {key}: {value}")
    return "\n".join(lines)


@mcp.tool()
async def get_device_shadow() -> str:
    """Get the full reported device shadow — the most comprehensive status snapshot."""
    try:
        data = await get_client().get_reported()
    except TrydanError as exc:
        return f"Error: {exc}"
    if data is None:
        return "No reported data returned."
    if not isinstance(data, dict):
        return f"Reported: {data}"
    lines = ["Device shadow (reported):"]
    for key, value in data.items():
        lines.append(f"  {key}: {value}")
    return "\n".join(lines)


@mcp.tool()
async def reboot_charger() -> str:
    """Reboot the charger remotely."""
    try:
        await get_client().reboot()
    except TrydanError as exc:
        return f"Error: {exc}"
    return "Reboot command sent to the charger."
