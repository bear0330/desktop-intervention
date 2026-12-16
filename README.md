# Desktop Intervention

Desktop Intervention is a user-authorized Windows background service that exposes small, bounded desktop interruption capabilities to an AI assistant or another trusted local client. The caller supplies the message, chooses the capabilities, and decides when to use or release them. The service owns execution, expiry and restoration. It has no task, goal, scheduling or strategy data.

## Architecture

```mermaid
flowchart LR
    Assistant -->|Authenticated HTTP or MCP| API[Local HTTP API]
    Assistant -->|stdio MCP| MCP[Independent MCP client]
    MCP -->|HTTP| API
    API --> Service[Intervention lifecycle]
    Service --> Display[NegativeScreen adapter]
    Service --> Alert[NirCmd adapter]
    Service --> Overlay[AutoHotkey adapter]
    Display --> Desktop[Windows desktop]
    Alert --> Desktop
    Overlay --> Desktop
    User[Local user] -->|Pause or resume| Service
```

HTTP is the single execution boundary. The hosted HTTP MCP endpoint and the optional stdio MCP client use the same API. NegativeScreen handles color effects; NirCmd handles audible and visible alerts; AutoHotkey v2 renders temporary screen overlays. Each adapter controls its own external processes or effects. The assistant can combine capabilities independently.

## Install on Windows

Download `desktop-intervention-setup.exe` from [GitHub Releases](https://github.com/bear0330/desktop-intervention/releases) or a successful [Windows Installer workflow](https://github.com/bear0330/desktop-intervention/actions/workflows/windows-installer.yml). Setup is per-user and unsigned. It automatically provisions the verified official [NegativeScreen](https://github.com/mlaily/NegativeScreen/releases) [NirCmd](https://www.nirsoft.net/utils/nircmd.html) and [AutoHotkey v2](https://github.com/AutoHotkey/AutoHotkey) packages in `tools/` when their default executables are missing. Versions and archive SHA-256 digests are maintained in [ToolCatalog.py](src/desktop_intervention/ToolCatalog.py); the original distributions, including their documentation and license files, are retained in `tools/distributions/`.

AutoHotkey is extracted from the official portable archive; only the interpreter is used. It runs on demand with the packaged overlay script, then exits. Setup leaves file associations, PATH and AutoHotkey startup settings unchanged.

The optional tool paths in the wizard select an existing executable. Leave them blank for automatic provisioning or to retain the configured paths on upgrade. A failed download or hash check is reported in setup details; retry or select trusted local copies. Setup starts the API and authenticated HTTP MCP as an interactive user logon task, running directly in a windowless Windows executable. The user can find the task in Task Scheduler.

The default location is `%LOCALAPPDATA%/Programs/desktop-intervention`. Upgrades stop the old task and replace the application-owned `_internal` runtime; config.json, token, tools and logs are preserved. The installer adjusts NegativeScreen's per-user configuration and retains a backup. Uninstall restores the original configuration if the installed copy remains unchanged, removes the task, service, local token and this application's MCP entries, and retains the external tools and user configuration. A separately running NegativeScreen with its API disabled must be exited before setup so the configured instance can start.

Setup leaves AI client configurations alone. Clients explicitly selected by the user may register the stdio MCP via [mcp-install](https://github.com/nuwainfo/mcp-install); legacy automatic entries are cleaned up once during upgrade.

## Use the service

The local API documentation is at http://127.0.0.1:8765/docs. The Streamable HTTP MCP endpoint is http://127.0.0.1:8765/mcp/. Streamable HTTP is MCP's HTTP transport. Send `Authorization: Bearer <token>`, using the secret stored in `api-token.txt` in the install directory. A remote assistant can use an authenticated HTTPS tunnel to Desktop Intervention only. A tunnel is a protected network connection to the local service; it is configured separately. Keep the local NegativeScreen endpoint private.

The MCP tool `listCapabilities` describes available effects, alert kinds, overlay modes and their input schemas. The service returns managed intervention lifetimes and process state, not actual visual or audio telemetry.

| MCP tool | Purpose |
| --- | --- |
| `listCapabilities` | Discover installed capabilities and bounds |
| `listDisplayEffects`, `getDisplayStatus` | Discover color modes and inspect the color lease |
| `setDisplayEffect`, `restoreDisplay` | Apply or restore a bounded color effect |
| `setAlert(kind, options)` | Apply or replace a beep, speech, notification or dialog |
| `stopAlert(kind)` | Stop one alert kind |
| `showOverlay(options)`, `hideOverlay` | Show or release a temporary topmost overlay |
| `getInterventionStatus` | Inspect all managed interventions and local pause state |
| `clearAllInterventions` | Release all managed effects and alerts |

The API routes and exact field constraints are maintained by the generated OpenAPI schema and [Contracts.py](src/desktop_intervention/Contracts.py). Display effects include grayscale, inversion and red. An alert has a duration; a repeat interval of zero means one launch. Each kind has its own lease, a time-limited record of the requested intervention. A new request of the same kind replaces the old one. A positive repeat interval schedules another launch when the previous process has exited, until the duration ends.

| Alert kind | External command | Options used |
| --- | --- | --- |
| beep | [beep](https://nircmd.nirsoft.net/beep.html) | frequencyHz, toneMilliseconds, repeatIntervalSeconds, durationSeconds |
| speech | [speak](https://nircmd.nirsoft.net/speak.html) | message, rate, volume, repeatIntervalSeconds, durationSeconds |
| notification | [trayballoon](https://nircmd.nirsoft.net/trayballoon.html) | title, message, durationSeconds, repeatIntervalSeconds |
| dialog | [infobox](https://nircmd.nirsoft.net/infobox.html), [win settopmost](https://nircmd.nirsoft.net/win.html) | title, message, durationSeconds, repeatIntervalSeconds |

The dialog adapter requests topmost for the window owned by its own process. Speech uses the Windows speech engine and its available voices; notification visibility depends on Windows notification settings. Text fields accept printable plain text, including Chinese; NirCmd's quote and variable expansion syntax is rejected. A notification already stored in the Windows notification center may remain after the owned process stops.

Example MCP argument object for `setAlert`:

```json
{
    "kind": "speech",
    "options": {
        "message": "Please review your current activity.",
        "durationSeconds": 30,
        "repeatIntervalSeconds": 10
    }
}
```

### Screen overlay

An overlay is a temporary topmost window that covers part or all of a monitor. The assistant supplies the text and appearance. The same packaged [ScreenOverlay.ahk](src/desktop_intervention/ScreenOverlay.ahk) script renders a banner across the top, a centered panel or a full-screen panel.

The `showOverlay` MCP tool accepts `options`; the HTTP API accepts that object directly at PUT /api/v1/overlay. For example:

```json
{
    "message": "Please review your current activity.",
    "mode": "fullscreen",
    "durationSeconds": 15,
    "opacity": 0.65,
    "backgroundColor": "#181818",
    "textColor": "#FFFFFF",
    "fontSize": 28,
    "monitor": 0,
    "clickThrough": true,
    "dismissOnEscape": true
}
```

The exact limits and defaults are in [Contracts.py](src/desktop_intervention/Contracts.py) and capability discovery. Omit monitor to use the primary monitor, use 0 for all monitors, or specify a one-based Windows monitor index. Click-through lets the mouse operate underlying windows; disabling it intercepts mouse input only within the overlay. The script does not capture normal keyboard input. The overlay duration is capped at 60 seconds; its independent timer exits even if the API stops unexpectedly. With `dismissOnEscape: true` (default), pressing Esc releases only the overlay and subsequent interventions remain available. Set it to `false` for a timed overlay that stays visible during ordinary Escape presses. The dedicated emergency override is described in [Local override and safety](#local-override-and-safety). Normal expiry or the assistant's hide operation also releases only the overlay. The caller may replace the current overlay or combine it with existing color effects and alerts. Its text is data passed to a fixed script, never executable script content.

The renderer uses the Windows monitor geometry and font system. Very long text at a large font size can exceed the available space; choose concise text and an appropriate size. Monitor numbering is resolved by AutoHotkey at launch. The API reports the managed process lifetime, not a guarantee of visibility on every desktop; renderer errors are logged.

### Suggested combinations

The caller chooses an appropriate level and supplies the text. These are examples of independent capabilities, not an automatic escalation policy.

| Intensity | Example |
| --- | --- |
| Light | One notification |
| Noticeable | A short speech message |
| Strong | A temporary color effect plus speech |
| Very noticeable | A dialog plus a color effect |
| Stronger | Short centered or full-screen overlay with `dismissOnEscape: false` plus an audible alert |
| Repeated | Bounded dialog and periodic sound or speech |

Use a proportionate duration, keep emergency work accessible, and release interventions when no longer needed. Application-specific window blocking is outside the capability set.

## Local override and safety

Start menu → Desktop Intervention → **Pause all interventions** clears managed actions and prevents new ones until **Resume interventions** is selected locally. While an overlay is displayed, Ctrl+Shift+F12 provides the same emergency pause and immediately closes the overlay, regardless of `dismissOnEscape`. The local shortcut is available even when the overlay's mouse input is intercepted. Ordinary keyboard input remains available to the underlying application. Pause state is preserved in the installation directory. The caller can release all managed actions but only the local user can resume. NegativeScreen's native Win+Alt+N toggles its effect, and Win+Alt+H exits it. Its local exit is respected until the service restarts.

The service accepts only validated operations. It launches a configured executable with fixed argument structures; remote callers cannot supply executable paths, arbitrary NirCmd commands or process IDs. It owns and stops only its own alert processes. Use the tool only where temporary audio or visual interruption is appropriate. The overlay has its own expiry and local pause check. A forced service termination or system crash may prevent automatic cleanup of the other capabilities; an independent watchdog is not shipped. The local user can stop the scheduled task or revoke the connection credential if needed.

## Development and verification

Install Python 3.11+ and dependencies with `python -m pip install -e .`. Set `DESKTOP_INTERVENTION_TOKEN` to a private random token, copy config.example.json to config.json and set the desired executable paths. For a source checkout, configure NegativeScreen with ActiveOnStartup=false, EnableApi=true and ApiListeningUri=http://localhost:8990/; exit the old instance before starting `desktop-intervention-api`. The API starts NegativeScreen when needed and reuses an already responsive instance. On orderly shutdown it releases managed effects and terminates only the NegativeScreen instance it started. The adapter settles asynchronous SET/ENABLE commands before reasserting the effect; HTTP acknowledgement is not visual confirmation.

For stdio, run `desktop-intervention-mcp` with DESKTOP_INTERVENTION_TOKEN and optional DESKTOP_INTERVENTION_API_URL. To explicitly register an installed client, use `desktop-intervention.exe install --target claude-desktop` with the actual desired target. The standalone client only calls the HTTP API.

Run the full scenario suite:

```bash
python -m unittest discover -s tests -p "*Test.py" -v
```

The tests use a real MCP client and live HTTP server, isolated external process substitutes, and verified package downloads during Windows installer CI. The real NegativeScreen endpoint can be selected via DESKTOP_INTERVENTION_TEST_NEGATIVESCREEN_URL for an explicitly authorized desktop test. DESKTOP_INTERVENTION_TEST_NIRCMD selects a dedicated executable substitute that records its invocation. DESKTOP_INTERVENTION_TEST_AUTOHOTKEY selects the real portable interpreter on an isolated Windows desktop; CI inspects actual overlay windows, opacity, click-through, independent exit, ordinary Escape dismissal and the emergency keyboard shortcut. Other environments use an isolated process substitute when available. Verify physical color, audio, notification, dialog topmost, overlay layout on each monitor, expiry and local pause on Windows before relying on remote interventions. Logs are available in runtime.log and mcp-registration.log.

To build the Windows installer, install NSIS and PyInstaller and run `python scripts/Build.py`. GitHub Actions verifies the exact installed version, clean setup, visible setup controls, upgrade, task and MCP lifecycle, and uploads an installer only after successful tests. A successful main build publishes the versioned release.

The original engineering standards are provided privately by the owner; see [AGENTS.md](AGENTS.md).
