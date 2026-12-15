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

The API is the sole owner of effect leases, authentication, restoration and local executable lifecycle. MCP is an HTTP client; it does not import the API or desktop backend. NegativeScreen is an externally installed program, not bundled. Other free or paid adapters can be added when needed; FocusMe and Cold Turkey are not integrated.

## Windows installation (recommended)

Download `desktop-intervention-setup.exe` from a successful [Windows Installer workflow](https://github.com/bear0330/desktop-intervention/actions/workflows/windows-installer.yml) artifact, or from a published [GitHub release](https://github.com/bear0330/desktop-intervention/releases) once available. Run the setup wizard; it installs the bundled Python runtime and dependencies per user, without Python, pip, uv or administrator access. Select your existing NegativeScreen executable and optionally register the MCP server with detected AI clients through mcp-install. Setup creates a local configuration and random API token; upgrades preserve both. It does not start or configure NegativeScreen automatically during installation.

Before starting the API, complete the one-time NegativeScreen configuration below. Use **Desktop Intervention → Start API** in the Windows Start menu, and **Edit configuration** to change executable paths. Close the API with Ctrl+C in its console for orderly restoration. No automatic startup at Windows login is configured. Use **Register MCP** or **Remove MCP registration** from the Start menu if needed. The uninstaller removes the application and local token, preserves config.json and external tools, and asks whether to remove MCP registration. Keep the install directory private. The installer is not code-signed yet.

## Windows development setup (source checkout)

1. Download and run [NegativeScreen](https://github.com/mlaily/NegativeScreen). In its tray menu select Edit Configuration, set the following values, save, then exit NegativeScreen (Win+Alt+H). This is a one-time setup. Run the intervention API in your logged-in desktop session.

   ```ini
   ActiveOnStartup=false
   EnableApi=true
   ApiListeningUri=http://localhost:8990/
   ```

   Keep the NegativeScreen port local. The intervention API will start NegativeScreen and wait for the version endpoint; do not start it manually again.

2. Clone this repository and install the package in a Python 3.11+ virtual environment.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -e .
   ```

3. Copy config.example.json to config.json and set the actual executable paths. For example:

   ```json
   {
       "negative_screen_executable": "D:/Utilities/NegativeScreen/NegativeScreen.exe",
       "nircmd_executable": "D:/Utilities/NirCmd/nircmd.exe"
   }
   ```

   Relative paths are resolved from the configuration file directory. Defaults are tools/NegativeScreen.exe and tools/nircmd.exe. NirCmd's path is reserved for its future adapter; it is not started or required in this release. The API never accepts executable paths or commands from remote callers.

4. Set a private random API token and start the local API. Retain the token securely for the MCP process; do not commit it.

   ```powershell
   $env:DESKTOP_INTERVENTION_TOKEN = python -c "import secrets; print(secrets.token_hex(32))"
   desktop-intervention-api
   ```

   The API listens on 127.0.0.1:8765. Optional config.json keys: api_port (8765), negative_screen_url ("http://localhost:8990/"), negative_screen_executable and nircmd_executable. DESKTOP_INTERVENTION_CONFIG can select a different JSON file.

5. In a separate PowerShell session, set DESKTOP_INTERVENTION_TOKEN to the same secret and invoke the API:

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

**Local override:** NegativeScreen's default Win+Alt+N toggles its effect; Win+Alt+H exits it immediately. Exit stops the backend; the API does not automatically relaunch it during the same API session. Stop the API or revoke its token to prevent new commands. A forced API termination, system crash, or unavailable NegativeScreen can prevent automatic restoration; no independent watchdog is shipped in this version. Do not use this tool when a normal display is required for safety or accessibility. It does not block input or lock applications.

## Executable lifecycle

At API startup, an existing responsive NegativeScreen endpoint is reused without taking ownership. Otherwise the configured executable is launched without a shell, using its directory as the working directory; the API waits up to 15 seconds for the version endpoint and disables any initial effect. Missing executables, unexpected endpoints and startup failures stop API startup with an error. On orderly shutdown, the API restores its effect, then disables and terminates only the NegativeScreen process it launched. An already running instance is left running. If restoration fails, the owned process is left available for the native exit shortcut rather than forcibly terminated with an uncertain screen state. NegativeScreen has no exit API; managed termination is not a graceful application-specific exit. No automatic relaunch after user exit is performed. Configure ActiveOnStartup=false before the first managed launch.

## MCP

Run `desktop-intervention-mcp` with DESKTOP_INTERVENTION_TOKEN and optionally DESKTOP_INTERVENTION_API_URL (default http://127.0.0.1:8765). It uses stdio and calls the API over HTTP. The API must already be running; it manages NegativeScreen.

Register with the existing [mcp-install](https://github.com/nuwainfo/mcp-install) package, from this repository root:

```powershell
$env:DESKTOP_INTERVENTION_MCP_BINARY = (Get-Command desktop-intervention-mcp).Source
desktop-intervention-install --app-config install.config.json --target codex --print
desktop-intervention-install --app-config install.config.json --target codex
```

Select the actual assistant target. The binary environment variable registers the installed virtual environment executable directly; keep that environment available. Without it, mcp-install uses uvx and requires an available distribution or explicit --from source. Review the generated command before installation. The installer may store the forwarded token in the assistant configuration; protect that file.

MCP tools: listDisplayEffects, getDisplayStatus, setDisplayEffect, restoreDisplay. For remote assistants, use an authenticated HTTPS tunnel to the intervention API only, never to NegativeScreen itself. Keep the bearer token and add tunnel-side access controls. Tunnel deployment is not included in v0.1.

## Windows installer build

GitHub Actions builds the self-contained executable using PyInstaller and the setup wizard using NSIS. The build runs source scenario tests, installs the setup silently in an isolated directory, then runs the real MCP/HTTP core flow against the installed binary. Only successful builds upload an installer artifact; published releases attach it after verification. On a Windows development machine with NSIS installed, run `python -m pip install . pyinstaller` and `python scripts/Build.py`.

## Verification

```bash
python -m unittest discover -s tests -p "*Test.py" -v
```

Core tests use the real MCP stdio client, live local HTTP service and an isolated HTTP substitute for the external Windows program. To exercise a real dedicated NegativeScreen instance, explicitly set DESKTOP_INTERVENTION_TEST_NEGATIVESCREEN_URL=http://localhost:8990/ before the run; this visibly changes the screen. Verify grayscale, inversion, expiry, manual restore and native exit on Windows before relying on it remotely. No production credentials are used.

The original engineering standards are supplied privately by the owner; see AGENTS.md.
