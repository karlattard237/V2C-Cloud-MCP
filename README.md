# V2C MCP Server

An MCP (Model Context Protocol) server that exposes your [V2C Trydan](https://v2charge.com/) EV charger to AI assistants like Claude. Control and monitor your charger using natural language.

> Built with [FastMCP](https://github.com/jlowin/fastmcp) using Streamable HTTP transport.

---

## Features

- **Monitor** live charging status, session energy, and estimated cost
- **Control** charge current, power mode, and PV solar integration
- **Schedule** charging timers with per-day granularity
- **Automate** charge-for-duration and charge-to-kWh sessions
- **Manage** lock/unlock, reboot, and device shadow inspection

---

## Tools

| Tool | Description |
|---|---|
| `get_status` | Live data: power, energy, current, errors |
| `get_session_summary` | Natural-language session summary with estimated cost |
| `get_charging_stats` | Cumulative charging statistics |
| `get_device_shadow` | Full device shadow snapshot |
| `list_devices` | List all V2C devices on your account |
| `start_charging` | Start or resume a charging session |
| `stop_charging` | Pause / stop charging |
| `set_charge_current` | Set charging current (6–32 A) |
| `set_min_intensity` | Set minimum allowed current (6–32 A) |
| `set_power_mode` | Set dynamic power mode |
| `set_pv_mode` | Set PV mode: `0` = PV+Min, `1` = Exclusive PV, `2` = Max Power |
| `set_charging_timer` | Configure a native built-in charging timer |
| `charge_for_minutes` | Charge for a fixed number of minutes, then stop |
| `charge_until_kwh` | Charge until a target kWh is delivered, then stop |
| `start_charge_for_minutes` | Start and auto-stop after N minutes (single call) |
| `start_charge_until_kwh` | Start and auto-stop at target kWh (single call) |
| `lock_charger` | Lock the charger — prevents new sessions |
| `unlock_charger` | Unlock the charger |
| `reboot_charger` | Remotely reboot the charger |
| `toggle_dynamic_power` | Enable or disable dynamic power balancing |

---

## Requirements

- Python 3.12+
- A V2C Trydan charger with cloud API access
- Your V2C API key and device ID

---

## Installation

```bash
git clone https://github.com/karlattard237/V2C-Cloud-MCP.git
cd v2c-cloud-mcp

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

---

## Configuration

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

```env
V2C_API_KEY=your_api_key_here
V2C_DEVICE_ID=your_device_id_here

# Optional — defaults to https://v2c.cloud/kong/v2c_service
# V2C_BASE_URL=https://v2c.cloud/kong/v2c_service

# Port the MCP server listens on
MCP_PORT=8000
```

---

## Running

```bash
source .venv/bin/activate
python main.py
```

The server starts on `http://0.0.0.0:<MCP_PORT>/mcp` (default port 8000).

---

## Running as a systemd Service (Linux)

Create `/etc/systemd/system/v2c-cloud-mcp.service`:

```ini
[Unit]
Description=V2C Trydan MCP Server
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/home/youruser/v2c-cloud-mcp
ExecStart=/home/youruser/v2c-cloud-mcp/.venv/bin/python main.py
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable v2c-cloud-mcp
sudo systemctl start v2c-cloud-mcp
sudo systemctl status v2c-cloud-mcp
```

View logs:

```bash
journalctl -u v2c-cloud-mcp -f
```

---

## Connecting to Claude

1. Go to **Claude.ai → Settings → Connectors**
2. Add a new connector
3. Set the URL to your server's public endpoint, e.g.:
   ```
   https://your-domain.example.com/mcp
   ```
4. Save and enable the connector

The server uses Streamable HTTP transport — no SSE or WebSocket configuration needed.

> **Security note:** This server does not implement application-level authentication. It is intended to be placed behind a secure tunnel (e.g. [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/)) that handles access control. Do not expose port 8000 directly to the internet.

---

## Exposing via Cloudflare Tunnel (recommended)

If you are running this on a home server or behind NAT, Cloudflare Tunnel is the recommended way to make the MCP endpoint reachable without opening firewall ports.

This project uses **Cloudflare Zero Trust** with a remotely managed tunnel (no local `config.yml` — all ingress rules are configured via the Zero Trust dashboard).

### Setup

1. Install and authenticate `cloudflared` on your server
2. Create a tunnel in the [Cloudflare Zero Trust dashboard](https://one.dash.cloudflare.com) → Networks → Tunnels
3. Under **Public Hostnames**, add a new entry:
   - **Subdomain:** `v2c-cloud-mcp` (or your choice)
   - **Domain:** your Cloudflare domain
   - **Service:** `http://localhost:8000`
4. Under **Additional Application Settings → HTTP Settings**, set:
   - **HTTP Host Header:** `localhost:8000`

   > This is required. Without it, FastMCP's host validation rejects requests with HTTP 421.

5. Use `https://v2c-cloud-mcp.yourdomain.com/mcp` as your connector URL in Claude

### Notes

- Do **not** use `cloudflared tunnel route dns` to create the DNS record — create it via the dashboard only, or you will get a duplicate record error when saving
- The tunnel runs as a systemd service under your user account, independently of the MCP service
- Traffic from Cloudflare reaches the server over localhost — the MCP port never needs to be exposed to the internet

---

## Example Usage

Once connected, you can control your charger with natural language in Claude:

- *"What's my current charging status?"*
- *"Set the charge current to 16 amps"*
- *"Charge until 20 kWh have been delivered"*
- *"Set a timer for every weekday from midnight to 6am"*
- *"Enable exclusive PV mode"*
- *"How much has today's session cost so far?"*

---

## Project Structure

```
v2c-cloud-mcp/
├── main.py          # Entry point — starts the MCP server
├── config.py        # Loads environment variables
├── tools.py         # MCP tool definitions
├── trydan.py        # V2C API client
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## License

MIT

---

## Credits

Built with the assistance of [Claude](https://claude.ai) (Anthropic).
