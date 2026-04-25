"""Entrypoint for the v2c-cloud-mcp server.

Runs the FastMCP server over Streamable HTTP so it can be exposed publicly
(e.g. via Cloudflare Tunnel) and consumed by claude.ai as a remote MCP
connector.
"""

from __future__ import annotations

import logging
import sys

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

import config
from tools import mcp


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stderr,
        format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
    )
    log = logging.getLogger("v2c-cloud-mcp")

    try:
        config.validate()
    except config.ConfigError as exc:
        log.error("Configuration error: %s", exc)
        sys.exit(1)

    if not config.V2C_DEVICE_ID:
        log.warning(
            "V2C_DEVICE_ID is not set — most tools will fail until you set it. "
            "Run the `list_devices` tool to discover your device ID."
        )

    # Expose Streamable HTTP at /mcp so the public URL matches what claude.ai
    # expects (`https://<host>/mcp`).
    mcp.settings.streamable_http_path = "/mcp"

    # FastMCP auto-enables DNS rebinding protection when host defaults to
    # 127.0.0.1, which rejects the public Host header Cloudflare Tunnel
    # forwards. Disable it before streamable_http_app() builds the session
    # manager, which is where this setting is consumed.
    mcp.settings.transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    )

    inner_app = mcp.streamable_http_app()

    app = ProxyHeadersMiddleware(inner_app, trusted_hosts="*")

    log.info(
        "Starting v2c-cloud-mcp (Streamable HTTP transport) on 0.0.0.0:%d — endpoint /mcp",
        config.MCP_PORT,
    )
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=config.MCP_PORT,
        log_level="info",
        access_log=False,
        root_path="",
    )


if __name__ == "__main__":
    main()
