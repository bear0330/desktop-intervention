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

Download `desktop-intervention-setup.exe` from a successful [Windows Installer workflow](https://github.com/bear0330/desktop-intervention/actions/workflows/windows-installer.yml) or a published release. Setup installs the runtime per user, creates credentials, registers an interactive Windows logon task and starts the API and authenticated HTTP MCP endpoint together. No separate start step. No AI client is automatically registered; the personal assistant connects to the authenticated HTTP MCP endpoint. Windows Services use Session 0; the per-user scheduled task intentionally runs in the interactive desktop session without elevation. It is visible in Task Scheduler and has no restart-on-failure policy. The task runs the API and HTTP MCP directly in a windowless Windows GUI-subsystem executable with output redirected to runtime.log; no console subprocess is launched. Both the background and console executables share one packaged runtime. Setup and removal invoke their helpers without opening console windows. The separate console-capable executable remains available for explicit CLI or stdio MCP usage.

The default executable is `%LOCALAPPDATA%/Programs/desktop-intervention/tools/NegativeScreen.exe`. Setup creates the default tools folder before showing the wizard. Use Open default tools folder on the executable selection page, copy NegativeScreen.exe into it, then click Next; or browse to an existing executable. No manual directory creation is required. The configuration and token are preserved across upgrades. Only the configuration shortcut remains in the Start menu. Uninstall requests orderly shutdown, removes the logon task and MCP registration, then removes application files and the local token. External tools and config.json are retained. Runtime logs are available in the installation directory. Setup creates or adjusts NegativeScreen's per-user configuration, enables its local API, disables automatic color effects, preserves the original file and restores it on uninstall if it has not changed. If it has been edited after setup, uninstall preserves the edited file and the original backup instead. If NegativeScreen is already running with its API disabled, exit that instance once and rerun setup; setup does not forcibly terminate externally started processes. The installer is not code-signed.

The packaged runtime exposes REST on http://127.0.0.1:8765/api/v1 and authenticated Streamable HTTP MCP on http://127.0.0.1:8765/mcp/ (both use the same local token). The optional stdio MCP client remains an independent HTTP client; only explicitly selected clients launch it on demand. Remote access is not enabled by setup.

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

At API startup, an existing responsive NegativeScreen endpoint is reused without taking ownership. Otherwise the configured executable is launched without a shell, using its directory as the working directory; the API waits up to 15 seconds for the version endpoint and disables any initial effect. Missing executables, unexpected endpoints and startup failures stop API startup with an error. On orderly shutdown, the API restores its effect, then disables and terminates only the NegativeScreen process it launched. An already running instance is left running. If restoration fails, the owned process is left available for the native exit shortcut rather than forcibly terminated with an uncertain screen state. NegativeScreen has no exit API; managed termination is not a graceful application-specific exit. No automatic relaunch after user exit is performed. The installer configures ActiveOnStartup=false before the first managed launch; source checkouts require manual configuration.

## MCP

Run `desktop-intervention-mcp` with DESKTOP_INTERVENTION_TOKEN and optionally DESKTOP_INTERVENTION_API_URL (default http://127.0.0.1:8765). It uses stdio and calls the API over HTTP. The API must already be running; it manages NegativeScreen.

Register with the existing [mcp-install](https://github.com/nuwainfo/mcp-install) package, from this repository root:

```powershell
$env:DESKTOP_INTERVENTION_MCP_BINARY = (Get-Command desktop-intervention-mcp).Source
desktop-intervention-install --app-config install.config.json --target claude-desktop --print
desktop-intervention-install --app-config install.config.json --target codex
```

Select the actual assistant target only if it needs stdio. For an installed Windows package, run `desktop-intervention.exe install --target claude-desktop` with the desired supported target; `--target` must be explicit. The binary environment variable registers the installed virtual environment executable directly; keep that environment available. Without it, mcp-install uses uvx and requires an available distribution or explicit --from source. Review the generated command before installation. The installer may store the forwarded token in the assistant configuration; protect that file.

MCP tools: listDisplayEffects, getDisplayStatus, setDisplayEffect, restoreDisplay. For remote assistants, use an authenticated HTTPS tunnel to the intervention API only, never to NegativeScreen itself. Keep the bearer token and add tunnel-side access controls. Tunnel deployment is not included in v0.1.

## Windows installer build

GitHub Actions builds the self-contained executable using PyInstaller and the setup wizard using NSIS. The build runs source scenario tests, installs the setup silently in an isolated directory, then tests both live HTTP transports and verifies automatic task removal. Only successful builds upload an installer artifact. A successful main-branch build automatically publishes a versioned GitHub Release with the tested installer; bump the package version for each new release. On a Windows development machine with NSIS installed, run `python -m pip install . pyinstaller` and `python scripts/Build.py`.

## Verification

```bash
python -m unittest discover -s tests -p "*Test.py" -v
```

Core tests use the real MCP stdio client, live local HTTP service and an isolated HTTP substitute for the external Windows program. To exercise a real dedicated NegativeScreen instance, explicitly set DESKTOP_INTERVENTION_TEST_NEGATIVESCREEN_URL=http://localhost:8990/ before the run; this visibly changes the screen. Verify grayscale, inversion, expiry, manual restore and native exit on Windows before relying on it remotely. No production credentials are used.

The original engineering standards are supplied privately by the owner; see AGENTS.md.

### MCP client registration diagnostics

Setup starts the authenticated REST and HTTP MCP runtime without registering AI clients. Upgrade from v0.1.0–v0.1.2 removes the previous automatic registrations once; a retained legacy registration log also allows cleanup after an older uninstall. Subsequent upgrades preserve manually selected clients. Registration and removal use mcp-install 0.3.1. Uninstall attempts removal independently for all supported clients, affecting only the desktop-intervention server entry; individual failures are recorded in `mcp-registration.log` (API token redacted), retained for manual cleanup. The legacy cleanup is recorded as attempted even if individual removals fail; repeat `unregister-clients` manually if necessary. No extra setup choices are required.

### NegativeScreen effect switching

NegativeScreen acknowledges SET and ENABLE before its renderer finishes switching. The adapter allows a short settling interval and reasserts the requested effect once after enabling, within the same bounded API request. The caller does not need to repeat the request. The managed lease still begins at the original request, and the API reports command acceptance, not independently verified screen colors. This mitigates the reported stale first effect; real desktop verification remains necessary.

Upgrades stop the previous background task and replace the bundled `_internal` runtime rather than overlaying package metadata. The installer preserves user configuration, token, tools and logs outside that directory. CI checks the exact reported executable version before and after upgrading, including stale older distribution metadata. The setup wizard shows its version in the title.
