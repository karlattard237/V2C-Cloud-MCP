"""Configuration loader for v2c-cloud-mcp.

Reads `.env` from the project directory (or the parent process environment)
and exposes a small set of constants plus a `validate()` helper that the
entrypoint calls before starting the MCP server.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

V2C_API_KEY: str | None = os.getenv("V2C_API_KEY")
V2C_DEVICE_ID: str | None = os.getenv("V2C_DEVICE_ID")
V2C_BASE_URL: str = os.getenv("V2C_BASE_URL", "https://v2c.cloud/kong/v2c_service")

MCP_PORT: int = int(os.getenv("MCP_PORT", "8000"))


class ConfigError(RuntimeError):
    pass


def validate() -> None:
    """Raise ConfigError if required env vars are missing.

    V2C_API_KEY is mandatory. V2C_DEVICE_ID is optional at startup because the
    user may need to call `list_devices` first to discover it — individual
    tools will raise a clear error if they're invoked without a device id.
    """
    if not V2C_API_KEY:
        raise ConfigError(
            "V2C_API_KEY is not set. Copy .env.example to .env and fill in "
            "your API key from https://v2c.cloud (API section, left menu)."
        )
