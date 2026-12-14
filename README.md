# Desktop Intervention

A lightweight, user-authorized local desktop intervention toolkit. An assistant decides when to intervene; this project only executes bounded actions. It has no dependency on Compass Daily OS or any goal/strategy system.

## Architecture

```mermaid
flowchart LR
    Assistant -->|MCP stdio| MCP[Independent MCP client]
    Assistant -->|HTTP| API[Local HTTP API]
    MCP -->|HTTP| API
    API --> Service[Display service]
    Service --> NegativeScreen[NegativeScreen HTTP API]
    NegativeScreen --> Desktop[Windows desktop]
```

The API is the sole owner of effect leases, authentication and restoration. MCP is an HTTP client; it does not import the API or desktop backend. NegativeScreen is an externally installed program, not bundled. Other free or paid adapters can be added when needed; FocusMe and Cold Turkey are not integrated.

## Windows quick start

1. Download and run [NegativeScreen](https://github.com/mlaily/NegativeScreen). In its tray menu select Edit Configuration, set the following values, save and restart/reload NegativeScreen. Keep it in the logged-in desktop session, with the effect disabled before starting.

   ```ini
   EnableApi=true
   ApiListeningUri=http://localhost:8990/
   ```

   Keep the NegativeScreen port local. Confirm it responds in PowerShell:

   ```powershell
   Invoke-RestMethod http://localhost:8990/
   ```

2. Clone this repository and install the package in a Python 3.11+ virtual environment.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -e .
   ```

3. Set a private random API token and start the local API. Retain the token securely for the MCP process; do not commit it.

   ```powershell
   $env:DESKTOP_INTERVENTION_TOKEN = python -c "import secrets; print(secrets.token_hex(32))"
   desktop-intervention-api
   ```

   The API listens on 127.0.0.1:8765. Optional config.json keys: api_port (8765) and negative_screen_url ("http://localhost:8990/"). DESKTOP_INTERVENTION_CONFIG can select a different JSON file.

4. In a separate PowerShell session, set DESKTOP_INTERVENTION_TOKEN to the same secret and invoke the API:

   ```powershell
   $headers = @{ Authorization = "Bearer $env:DESKTOP_INTERVENTION_TOKEN" }
   $url = "http://127.0.0.1:8765/api/v1/display/intervention"
   Invoke-RestMethod -Method Put -Uri $url -Headers $headers -ContentType "application/json" -Body '{"mode":"grayscale","durationSeconds":15}'
   Invoke-RestMethod -Method Get -Uri $url -Headers $headers
   Invoke-RestMethod -Method Delete -Uri $url -Headers $headers
   ```

## API

All resource operations require the bearer token. The API is documented at http://127.0.0.1:8765/docs.

| Method | Resource | Purpose |
| --- | --- | --- |
| GET | /api/v1/display/effects | Supported modes and maximum duration |
| GET | /api/v1/display/intervention | Managed mode, expiry, pending restoration |
| PUT | /api/v1/display/intervention | Apply or replace a bounded color effect |
| DELETE | /api/v1/display/intervention | Disable the effect |

Built-in modes: grayscale, inversion, red. Duration: 1–900 seconds. A lease is an API-requested effect, not live desktop telemetry; NegativeScreen has no state-query endpoint. Only one local API process should control NegativeScreen. Expiry, manual release and graceful API shutdown disable the effect. Rejected commands return errors even when NegativeScreen responds with HTTP 200. Failed restoration is reported and retried up to three attempts; explicit DELETE may retry again.

**Local override:** NegativeScreen's default Win+Alt+N toggles its effect; Win+Alt+H exits it immediately. Exit is the reliable local stop if another assistant request could reapply a color effect. Stop the API or revoke its token to prevent new commands. A forced API termination, system crash, or unavailable NegativeScreen can prevent automatic restoration; no independent watchdog is shipped in this version. Do not use this tool when a normal display is required for safety or accessibility. It does not block input or lock applications.

## MCP

Run `desktop-intervention-mcp` with DESKTOP_INTERVENTION_TOKEN and optionally DESKTOP_INTERVENTION_API_URL (default http://127.0.0.1:8765). It uses stdio and calls the API over HTTP. The API and NegativeScreen must already be running.

Register with the existing [mcp-install](https://github.com/nuwainfo/mcp-install) package, from this repository root:

```powershell
$env:DESKTOP_INTERVENTION_MCP_BINARY = (Get-Command desktop-intervention-mcp).Source
desktop-intervention-install --app-config install.config.json --target codex --print
desktop-intervention-install --app-config install.config.json --target codex
```

Select the actual assistant target. The binary environment variable registers the installed virtual environment executable directly; keep that environment available. Without it, mcp-install uses uvx and requires an available distribution or explicit --from source. Review the generated command before installation. The installer may store the forwarded token in the assistant configuration; protect that file.

MCP tools: listDisplayEffects, getDisplayStatus, setDisplayEffect, restoreDisplay. For remote assistants, use an authenticated HTTPS tunnel to the intervention API only, never to NegativeScreen itself. Keep the bearer token and add tunnel-side access controls. Tunnel deployment is not included in v0.1.

## Verification

```bash
python -m unittest discover -s tests -p "*Test.py" -v
```

Core tests use the real MCP stdio client, live local HTTP service and an isolated HTTP substitute for the external Windows program. To exercise a real dedicated NegativeScreen instance, explicitly set DESKTOP_INTERVENTION_TEST_NEGATIVESCREEN_URL=http://localhost:8990/ before the run; this visibly changes the screen. Verify grayscale, inversion, expiry, manual restore and native exit on Windows before relying on it remotely. No production credentials are used.

The original engineering standards are supplied privately by the owner; see AGENTS.md.
