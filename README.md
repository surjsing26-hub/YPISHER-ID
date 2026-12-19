# YPISHER-ID2 v3.0

**CYBERSECURITY & IDENTITY SECURITY TOOLKIT · Sura-1**

YPISHER-ID2 is a Python command-line tool and first-party Flask service for
disclosed campaign links and voluntary, time-limited location sharing. Its
Linux installer supports common Linux package managers; Windows users can run
it with Python directly. It is intentionally not a covert tracking or
IP-geolocation tool.

## Project credentials

| Item | Value |
|---|---|
| Tool Name | YPISHER-ID2 |
| Developer | Sura-1 |
| GitHub | https://github.com/surjsing26-hub/YPISHER-ID |
| Version | v3.0 |
| Status | Development |
| License | MIT License |

## Quick start

Clone the repository and enter its folder:

```bash
git clone https://github.com/surjsing26-hub/YPISHER-ID.git
cd YPISHER-ID
```

Then follow the instructions for your operating system below.

### Linux

From the project directory (the directory containing `install.sh`), install
once, then launch the CLI:

```bash
bash install.sh
./ypisher
```

The installer creates a project-local `.venv`, installs Python dependencies
there, initializes SQLite, and makes the project launcher executable. It only
uses your system package manager if Python or venv support is missing. Supported
package managers: `apt`, `dnf`, `yum`, `pacman`, `zypper`, and `apk`.

#### Kali Linux and Ubuntu

The same beginner-friendly setup works on Kali and Ubuntu:

```bash
bash install.sh
./ypisher
```

Run those commands from the cloned project directory. The installer preserves
existing database and report files when run again.

### Windows (PowerShell)

Install Python 3.9 or newer, then install the app dependencies for your Windows
user and launch:

```powershell
py -3 -m pip install --user -r requirements.txt
py -3 main.py
```

### First use

1. Choose **01 · Link Generator**. Select **1** for a campaign link or **2**
   for a location-sharing link; enter the destination and, for location links,
   the session lifetime. The CLI prints a unique URL; copy it and share it only
   with the intended recipient. Campaign visitors see the destination and an
   optional analytics choice. Location-link visitors see a separate consent page.
2. In a second terminal, start the local service:
   - Linux: `./ypisher --serve`
   - Windows: `py -3 main.py --serve`
3. Open a local link in a browser on the same computer. Location-link visitors
   can decline and continue to the destination, or consent, grant browser
   location permission, and keep the sharing page open. Press **Enter** at the
   CLI dashboard to refresh the live-location feed, or choose **07 · Session
   Manager** to review active sessions and their latest authorized coordinates.
4. Choose **13 · Live Screen Sharing** to create a participant invitation and
   a separate private viewer link. The participant chooses what to share in
   their browser. Cross-device use requires your own HTTPS deployment.

Stop the local server with **Ctrl+C** in its terminal. On later Linux launches,
run `./ypisher`. On Windows, run `py -3 main.py`.
See [Install and run](#install-and-run)
for details and [CLI menu](#cli-menu) for all features.

The local Flask service is optional and is used only to serve disclosed links
and consent pages. It is not the primary interface or an operator dashboard.
The CLI remains the management interface; stop the local service with
**Ctrl+C**.

## Terminal experience

YPISHER-ID is a standalone CLI first. Its terminal console uses a custom
YPISHER-ID ASCII wordmark, color-coded module descriptions, and a live summary
read from the configured SQLite database. Rich provides bordered tables and
an honest activity spinner; Colorama/plain text are used if Rich is unavailable.
Each selected module reports its start, result or error, and measured elapsed
time. It does not show invented percentages, fake records, or unique-visitor
counts.

Enter a numbered module to run it; return to the menu when it finishes. Press
Enter to refresh the real database summary, or choose `00` to exit. The CLI
launches by default; `--serve` starts the optional local Flask service and
`--demo` displays current data without creating sample records.

Run a non-interactive visual tour of the current application data:

```bash
./ypisher --demo
```

This shows the operator console, link-generator form preview, real click analytics,
and session-manager records. The link preview is labeled and does not create
links. No demonstration clicks, sessions, visitors, or GPS values are faked.
The normal interactive CLI is `./ypisher` after Linux installation.

## README banners

The looping banner and static fallback are in `assets/`:

![YPISHER ID animated cyber banner](assets/ypisher-id-banner.gif)

![YPISHER ID static cyber banner](assets/ypisher-id-banner.png)

## Privacy and scope

- Campaign links show the destination before navigation. Visitors can continue
  without analytics. Only an affirmative checkbox records an anonymous
  continue-action count and timestamp.
- Counts are **not unique visits**. Campaign analytics do not store visitor IP
  addresses, referrers, user-agent strings, screen dimensions, cookies, or
  activity on the destination site. WebRTC signaling can temporarily include
  network candidates as described below.
- Location sharing is a separate, optional flow. The visitor sees what is sent,
  presses the consent button, and then must grant the browser's normal location
  permission. The page has a visible **STOP SHARING** action.
- The Link Generator can create a location-sharing wrapper for an
  operator-provided `http://` or `https://` destination. It shows the
  destination and consent request on a YPISHER page; it never injects code into
  or changes the third-party website. Recipients can continue without sharing.
- Precise coordinates are kept only as the latest point in an active session.
  Stopping or expiration erases them. Session URLs are bearer capabilities:
  share only with the intended participant. Location-session lifetimes are
  limited to 1–24 hours. The CLI dashboard and Session Manager show coordinates,
  accuracy, and the last update time only for active, consented sessions.
- IP inspection is strictly local parsing of an address supplied by the
  operator. There is no IP lookup, geolocation provider, or visitor IP handling.
- Location updates use the browser's Geolocation API and same-origin HTTP
  requests (limited to one update every five seconds). The app does not load
  external maps or send coordinates to a third-party map provider. Geolocation
  requires a secure browser context: HTTPS, or localhost.
- Live screen sharing is a separate, optional flow. The participant chooses a
  screen/window in the browser's native picker and can stop immediately. Video
  is sent through WebRTC and is not recorded. Each screenshot needs a fresh,
  visible participant approval; approved PNGs are saved on the session host.
  Participant and viewer URLs are separate bearer secrets. Pending invitations
  expire at their configured deadline; sharing sessions expire after two minutes
  without activity by default.
- Cross-device screen capture requires an HTTPS origin. The built-in
  development server intentionally binds only to localhost; use a properly
  configured HTTPS reverse proxy and production WSGI server for devices.
  WebRTC uses direct ICE candidates by default, which is intended for devices
  on the same local network. An optional STUN URL can help with network
  traversal; its provider may observe connection metadata such as public IP
  addresses. Offer/answer signaling, which can include network candidates, is
  briefly relayed through SQLite and deleted when delivered or when a session
  ends. The participant and viewer may see each other's network metadata.
  Some restrictive networks require a TURN relay; this project does not bundle
  one. Configure only connectivity providers you trust. Reverse-proxy access
  logs may also contain the capability URLs; protect or disable those logs.

Use campaign links only for content you own or are authorized to administer,
and share consent links only with participants who understand the purpose.

## Requirements

- Python 3.9+ (the Linux installer can install Python and venv support when a
  supported package manager is available)
- Bash and `apt`, `dnf`, `yum`, `pacman`, `zypper`, or `apk` to use `install.sh`
- Flask, Rich, and Colorama (installed inside the Linux project's `.venv` or
  into the Windows user's Python packages from `requirements.txt`)

On Linux, app dependencies are isolated in `.venv`. On Windows, `pip --user`
installs dependencies for the current user without a virtual environment.
Never bypass PEP 668 / externally managed Python protections with
`--break-system-packages`.

## Install and run

### Windows

Install Python 3.9 or newer, then open PowerShell in the project folder and run
these commands once:

```powershell
py -3 -m pip install --user -r requirements.txt
py -3 main.py
```

The CLI opens in that PowerShell window. To start the local web service in
another PowerShell window, run:

```powershell
py -3 main.py --serve
```

### Linux

From the project folder, run the installer once:

```bash
cd /path/to/YPISHER-ID
bash install.sh
```

The installer supports `apt`, `dnf`, `yum`, `pacman`, `zypper`, and `apk`.
It creates `.venv`, installs `requirements.txt` there, initializes the
database, and preserves existing application data. It may ask for your sudo
password only if Python or venv support needs to be installed. Launch from the
project directory:

```bash
./ypisher
```

#### Linux manual setup (unsupported package managers)

If your distribution does not use a supported package manager, install Python
3.9+ with venv support using its package manager. Then run from the project
directory:

```bash
cd /path/to/YPISHER-ID
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -c 'import database; database.initialize()'
chmod +x ypisher run.sh install.sh
./ypisher
```

Use `./ypisher --demo` for a visual tour or `./ypisher --serve` to start the
local web service. Stop the foreground server with **Ctrl+C**.

In the interactive CLI:

1. Create a disclosed campaign link; give it a meaningful campaign name and
   an `http://` or `https://` destination using **01 · Link Generator**.
2. Start the local service in a separate terminal with `./ypisher --serve`.
3. Optionally create a location-sharing consent page with **04 · Authorized
   Live Location**. The participant must open the page, agree, and grant the
   browser's location permission before sharing begins.
4. Review consented counts and session status in the dashboard; export JSON,
   TXT, or CSV reports with **08 · Report Generator**.

By default, the service binds only to `127.0.0.1:5000`; its URLs work only on
the same computer. To serve authorized participants on other devices, deploy
behind a production WSGI server and HTTPS reverse proxy, and set
`FISHER_PUBLIC_BASE_URL` to the public HTTPS origin when creating links. The
built-in Flask development server refuses non-loopback binding:
**do not expose it to the internet.** Browser geolocation requires a secure
context (HTTPS; localhost is treated as secure). Configure production access
logs to avoid retaining bearer tokens from URL paths or visitor IP addresses.

### Using a public HTTPS domain

Replace the example domain below with your own domain. DNS for the domain must
point to your deployment, and HTTPS must be configured on its reverse proxy.
Set the public origin in the environment used to create links:

```bash
export FISHER_PUBLIC_BASE_URL="https://links.example.com"
./ypisher
```

In PowerShell, use:

```powershell
$env:FISHER_PUBLIC_BASE_URL = "https://links.example.com"
py -3 main.py
```

The value must be an HTTPS origin only (scheme and domain, with no path, query,
or fragment). Keep the built-in `--serve` server on localhost; use a production
WSGI server behind the HTTPS reverse proxy for public traffic. Do not change
`FISHER_HOST` to `0.0.0.0` or expose the development server directly.

## Backup, recovery, and uninstall

Stop the CLI and web server before making a file-level backup. The default
database and approved screenshots are stored under `data/`; reports are under
`reports/`. Preserve these directories if you want to keep existing records.
For a custom `FISHER_DATABASE`, `FISHER_DATA_DIR`, or
`FISHER_SCREENSHOTS_DIR`, back up those configured locations too.

To restore a backup, stop the application and replace the configured SQLite
database file with its backup. Keep the existing `data/` and `reports/`
directories; the installer does not delete or recreate user records.

To uninstall the Linux app dependencies, remove only the project virtual
environment from the project directory:

```bash
rm -rf .venv
```

This leaves the source, database, screenshots, and reports untouched. Delete
the project folder and its data separately only if you intend to permanently
remove them.

## CLI menu

| Choice | Feature | What it does |
|---|---|---|
| `01` | Link Generator | Create a campaign link or an optional, recipient-consented location-sharing wrapper. |
| `02` | Click Analytics | Review consented continue-action counts. |
| `03` | IP Intelligence | Parse an IP address entered by the operator locally; no lookup is made. |
| `04` | Authorized Live Location | Create a time-limited location-sharing consent page. |
| `05` | Device Intelligence | Classify a user-agent string entered by the operator; it is not saved. |
| `06` | Activity Analytics | Review first-party consent and session events. |
| `07` | Session Manager | Review sessions, revoke location sharing, or deactivate campaign links. |
| `08` | Report Generator | Export records as JSON, TXT, or CSV. |
| `09` | Settings | View the active configuration. |
| `10` | Project Information | View the tool name, version, status, license, and repository. |
| `11` | Developer Information | View developer and repository credits. |
| `12` | Help & Documentation | Show menu guidance and documentation location. |
| `13` | Live Screen Sharing | Generate separate participant/viewer links, view sessions, request participant-approved screenshots, stop sessions, and export reports. |
| `14` | Version Information | View the current project version and development status. |
| `00` | Exit | Close the CLI. |

The main menu groups options under Links & Reports, Local Analysis,
Consented Sharing, Session Management, Project & Preferences, and Session
Control. On smaller terminals, it switches to a compact single-list layout.

Campaign and location-link destinations must use `http://` or `https://`.
Campaign visitors see the destination and can continue without opting into
analytics. Location-link visitors see the destination and can decline sharing,
or explicitly consent and grant browser permission. They can open the
destination in a separate tab while the sharing page remains open. Location
sessions expire after 1–24 hours; the default is one hour. Treat generated
share URLs as secret bearer links and give them only to the intended
participants.

The Live Screen Sharing menu contains:

```text
[01] Create session and print participant/viewer links
[02] List session status, expiry, and activity
[03] Open the authorized viewer
[04] Request one participant-approved screenshot
[05] Open a screenshot saved on this host
[06] Stop a session and clear signaling
[07] Export a session report
[00] Return to main menu
```

### Screen sharing: participant and viewer steps

1. Choose **13 · Live Screen Sharing**, then **01**. The CLI prints two
   different links: send the **participant invitation** only to the person
   sharing, and keep the **viewer link** private.
2. The participant opens their invitation, presses **Choose screen/window and
   start**, selects what to share in the browser's native picker, and confirms
   the browser permission. Nothing is shared before those actions.
3. The authorized viewer opens the viewer link (or uses menu option **03**).
   Cross-device use requires a configured HTTPS deployment.
4. To capture an image, the viewer uses option **04** or the viewer page's
   screenshot button. The participant sees an in-page request and must press
   **Approve and save this screenshot**. Declining captures and sends no image.
5. Approved PNGs are saved on the session host. Use option **05** to list and
   open them on that host; the viewer does not automatically receive a file.
6. The participant can press **STOP SHARING NOW** or use the browser's own
   sharing indicator. The operator can also stop the session with option
   **06**. Sessions expire automatically.

## Configuration

Environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `FISHER_DATA_DIR` | `<project>/data` | Database directory |
| `FISHER_DATABASE` | `<FISHER_DATA_DIR>/fisher-guide.sqlite3` | SQLite database path |
| `FISHER_REPORTS_DIR` | `<project>/reports` | Report output directory |
| `FISHER_ANALYTICS_RETENTION_DAYS` | `30` | Retention for consented click counts |
| `FISHER_LOCATION_RECORD_RETENTION_DAYS` | `30` | Retention for session/consent metadata |
| `FISHER_LOCATION_SESSION_HOURS` | `1` | Default location-session expiry |
| `FISHER_SCREEN_SESSION_HOURS` | `1` | Default screen-sharing session expiry (1–24 hours) |
| `FISHER_SCREEN_INACTIVE_SECONDS` | `120` | Screen-sharing inactivity timeout (minimum 30 seconds) |
| `FISHER_SCREENSHOTS_DIR` | `<FISHER_DATA_DIR>/screenshots` | Directory for participant-approved screenshots |
| `FISHER_SCREEN_STUN_URL` | unset | Optional trusted STUN server URL for WebRTC connectivity |
| `FISHER_HOST` | `127.0.0.1` | Development server bind host (loopback only) |
| `FISHER_PORT` | `5000` | Development server port |
| `FISHER_PUBLIC_BASE_URL` | unset | HTTPS origin used to construct share URLs |

Set these variables in the shell before starting the CLI or service. Database
files and reports can contain campaign destinations and, for active location
sessions, sensitive coordinates. JSON and CSV reports can include active
coordinates; secret link/session tokens are omitted. Restrict filesystem
permissions, back up only when necessary, and delete reports when no longer
needed. The CLI purges expired click analytics and old location-session metadata when
it starts. Pending screen sessions expire at their configured deadline;
inactivity expiration starts only after sharing begins. Expired screen sessions
are marked when accessed or listed, and their signaling queues are cleared.
Screenshot files remain on the host until manually removed.

## Development and tests

Install the requirements for your operating system, then run the focused tests
from the project folder.

Linux:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Windows PowerShell:

```powershell
py -3 -m unittest discover -s tests -v
```

The Flask application object is `app:app` for a production WSGI server.
Configure TLS and appropriate access controls before making it reachable by
other devices. The application does not implement operator accounts or
multi-tenant access control; generated tokens are bearer capabilities, not
user accounts.

For browser testing, open the participant invitation on one device and the
separate viewer URL on the authorized viewer device. HTTPS is mandatory away
from localhost because browsers restrict screen capture to secure contexts.
The local `--serve` command is intentionally localhost-only and is not a
cross-device HTTPS server. Do not expose it directly to the internet.

## Project layout

```text
app.py                  First-party disclosure, redirect, and consent endpoints
main.py                 Interactive CLI
modules/terminal_ui.py  Colored terminal console, module menu, and operation status
config.py               Paths, retention, and service configuration
database.py             SQLite schema and connection handling
modules/                Link, consent, session, analytics, and report logic
templates/              Optional local disclosure and consent pages
static/css/              Optional local service styles
static/js/               Optional explicit-consent browser workflows
tests/                  Focused core-flow tests
install.sh              Linux installer that creates an isolated virtual environment
ypisher                 Local CLI and web-service launcher
run.sh                  Compatibility launcher
assets/                  Animated GIF and static PNG README banners
```

## Troubleshooting

- **`install.sh: No such file or directory`:** change to the project folder
  containing `install.sh`, then run `bash install.sh`.
- **Installer cannot find a supported package manager:** install Python 3.9+
  and venv support using your distribution's package manager, then follow the
  manual setup commands above. Supported managers are `apt`,
  `dnf`, `yum`, `pacman`, `zypper`, and `apk`.
- **Installer stops during package installation:** check your internet
  connection and the package-manager output, then retry. Installing missing
  system Python/venv support requires root access or `sudo`.
- **`./ypisher` reports that it is not installed:** run `bash install.sh` from
  the project directory.
- **Python is missing or too old:** install Python 3.9 or newer with your
  operating system's package manager, then rerun the installer.
- **Windows reports a missing Python package:** run
  `py -3 -m pip install --user -r requirements.txt` from the project folder.
- **A generated link says the site cannot be reached:** start the web service in
  a second terminal with `./ypisher --serve`, then open the link in a browser on
  the same computer. By default, links use `http://127.0.0.1:5000`. Stop the
  server with **Ctrl+C** in that terminal.
- **The server reports that the address is already in use:** stop the other
  local server with **Ctrl+C**, or choose a free port with `FISHER_PORT` and
  create new links using that same configuration.
- **A generated link does not work on another device:** `127.0.0.1` points to
  the device opening the link, not the computer hosting the app. Remote use
  requires a properly configured HTTPS deployment and
  `FISHER_PUBLIC_BASE_URL`.
- **Location sharing is unavailable in the browser:** browser geolocation
  requires HTTPS or localhost, and the participant must consent and grant
  location permission.
