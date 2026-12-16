# VAY Monitor · v0.3.0

A local, read-only system dashboard built with React, Python, psutil, SQLite and aiohttp WebSockets. No hosted account or remote monitoring service is required.

- Follow logical CPU usage, RAM, disk capacity, disk I/O and network throughput.
- Check NVIDIA GPU utilization, VRAM, temperature, power draw and fan speed on supported machines.
- Compare the last minute, 15 minutes or 24 hours of performance and export CSV reports.
- Set alert thresholds and opt into desktop notifications.
- Filter the 50 largest visible processes by name or PID, ranked by resident memory.

## Windows x64 installer

1. Open [CI runs on main](https://github.com/ohi07/VAY-Monitor/actions/workflows/ci.yml?query=branch%3Amain). Sign in to GitHub and select a successful run for v0.3 or later.
2. Under **Artifacts**, download **VAY-Monitor-Windows-x64** and extract the ZIP. The unsigned installer ships alongside SHA256SUMS.txt. To compare the checksum, run `Get-FileHash .\VAY-Monitor-0.3.0-Setup-x64.exe` in the extracted folder.
3. Run **VAY-Monitor-0.3.0-Setup-x64.exe**. Launch **VAY Monitor** from Start. Python, the WMI bridge and the frontend assets are bundled.
4. Keep the console window open while monitoring. The dashboard opens in your default browser. Press Ctrl+C in the console to stop the server before updating or uninstalling.

Setup installs per user. Windows may display an unknown publisher warning. Remove the app from Windows Settings. Local history survives uninstallation in `%LOCALAPPDATA%\VAY Monitor Data`. GitHub Actions downloads expire. Build instructions are below.

## Windows from source

Install Python 3.11+ and Node.js with npm. In PowerShell run

```powershell
git clone https://github.com/ohi07/VAY-Monitor.git
cd VAY-Monitor
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci
.\.venv\Scripts\python.exe monitor.py
```

Open [the dashboard](http://127.0.0.1:8765). Use that exact address for the WebSocket origin check. Press Ctrl+C to stop. For later runs repeat only the last command from the project folder. To update an existing source clone, stop the server, run `git pull --ff-only`, then restart it.

## Linux and macOS

From the cloned repository with Python 3.11+ and npm installed

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
python monitor.py
```

## Optional sensors

**NVIDIA** — Run `nvidia-smi` in the terminal to check that the driver utility is on PATH. The monitor queries it about every three seconds. Each GPU gets a separate card. Charts and warnings use the highest reported utilization and the highest temperature across devices, which may come from different GPUs.

**Windows drive health** — Once a minute the app reads the Windows storage provider’s physical disk status. This is an OS status report, not a complete SMART diagnostic. Health is unavailable on other platforms and when access is denied. Disk read/write rates use system-wide psutil counters.

**Windows CPU temperature** — Run [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) with its WMI provider available. The installer includes the WMI bridge. For both Windows sensors in source builds, install the bridge and restart the monitor.

```powershell
.\.venv\Scripts\python.exe -m pip install pywin32
```

VAY Monitor reads CPU temperature sensors in the local LibreHardwareMonitor WMI namespace. No HTTP sensor server is needed. Availability depends on your hardware and permissions.

**Linux CPU temperature** — The hottest reading from supported psutil CPU sensor groups is shown. Missing sensors (common on macOS and virtual machines) are marked unavailable and cannot trigger alerts.

## Reading the dashboard

| View | Data |
| --- | --- |
| 1 min | Live samples about once per second, held in the tab |
| 15 min | One snapshot per five-second interval |
| 24 h | Five-minute averages of recorded snapshots |

The server collects samples even with no open browser. History starts at the first run and has gaps while the server is off. The first CPU and network readings warm up counters. Disk usage covers the volume containing monitor.py. Network rates aggregate interfaces. Short spikes may fall between snapshots.

Expand **Alert thresholds** and move the sliders. Warnings appear in the dashboard while a live reading reaches the selected threshold. They clear automatically. Settings persist in browser local storage. Choose **Enable desktop alerts** and allow notifications to receive a desktop warning when a threshold is crossed. Alerts are opt-in per tab, with a one-minute cooldown per metric. Keep the tab open. The browser and OS can restrict delivery.

**Export CSV** downloads the selected time range at the resolution shown above. Columns include UTC time, percentages, byte rates, temperatures in Celsius and GPU watts. Unsupported measurements are blank. GPU columns use the maximum available reading per metric across devices. Live per-CPU detail and process names are excluded.

## Privacy and storage

Keep the server on loopback. It has no authentication and exposes host and process details to local clients. Browser origin checks do not restrict native clients.

Only numeric metrics and timestamps go into `metrics.sqlite3` in the project folder for source runs or the user data folder for installed runs. Source upgrades preserve existing samples. The installer starts a separate database. The server prunes rows older than a day on each successful write. Stop the server and delete that database to reset history. If the folder is read-only, live monitoring continues without recording. Process names, PIDs and hostnames are never written to the history database.

## Development

After installing both dependency sets, run the following with the virtual environment active.

```sh
node --check app.js
python -m unittest -v
```

Tests use temporary databases and simulated hardware readings. The CI matrix covers Python 3.11 and 3.13 on Linux, Windows and macOS.

### Building the installer

Use x64 Python 3.12, npm, Inno Setup 6 and a clean virtual environment on Windows. From the repository root run

```powershell
python -m pip install -r requirements.txt "pyinstaller>=6.11,<7" pywin32
.\windows\build.ps1
```

The installer and checksum appear in `dist`. CI installs the package on a disposable Windows runner, verifies assets, the live stream and history, then uninstalls it before uploading the artifact.

[MIT License](LICENSE) · Abdur Rahman Ohi
