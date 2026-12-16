# VAY Monitor · v0.2

A local, read-only system dashboard built with React, Python, psutil, SQLite and aiohttp WebSockets. No hosted account or remote monitoring service is required.

- Follow CPU, RAM, disk usage and network throughput.
- Check NVIDIA GPU utilization, VRAM and temperature on supported machines.
- Compare the last minute, 15 minutes or 24 hours of performance.
- Set browser-local warning thresholds for utilization and temperature.
- Filter the 50 largest visible processes by name or PID, ranked by resident memory.

## Windows quick start

Install Python 3.11+ and Node.js with npm. In PowerShell run

```powershell
git clone https://github.com/ohi07/VAY-Monitor.git
cd VAY-Monitor
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci
.\.venv\Scripts\python.exe monitor.py
```

Open [the dashboard](http://127.0.0.1:8765). Use that exact address for the WebSocket origin check. Press Ctrl+C to stop. For later runs repeat only the last command from the project folder. To update an existing v0.1 clone, stop the server, run `git pull --ff-only`, then restart it.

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

**Windows CPU temperature** — Run [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) with its WMI provider available. Install the optional bridge in the project environment and restart the monitor.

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

Expand **Alert thresholds** and move the sliders. Warnings appear in the dashboard while a live reading reaches the selected threshold. They clear automatically. Settings persist in browser local storage. These are visual indicators only, with no background notifications or automatic actions.

## Privacy and storage

Keep the server on loopback. It has no authentication and exposes host and process details to local clients. Browser origin checks do not restrict native clients.

Only numeric metrics and timestamps go into `metrics.sqlite3` in the project folder. The server prunes rows older than a day on each successful write. Stop the server and delete that database to reset history. If the folder is read-only, live monitoring continues without recording. Process names, PIDs and hostnames are never written to the history database.

## Development

After installing both dependency sets, run the following with the virtual environment active.

```sh
node --check app.js
python -m unittest -v
```

Tests use temporary databases and simulated hardware readings. The CI matrix covers Python 3.11 and 3.13 on Linux, Windows and macOS.

[MIT License](LICENSE) · Abdur Rahman Ohi
