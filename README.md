# VAY Monitor

A local system dashboard built with React, Python, psutil and aiohttp WebSockets.

- CPU and memory history over the latest 60 samples
- Disk capacity for the drive containing monitor.py
- Aggregate network receive and transmit rates
- Filter the 50 largest visible processes by name or PID, ranked by resident memory

## Start on Windows

Install Python 3.11+ and Node.js with npm. In PowerShell run

```powershell
git clone https://github.com/ohi07/VAY-Monitor.git
cd VAY-Monitor
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci
.\.venv\Scripts\python.exe monitor.py
```

Open [the dashboard](http://127.0.0.1:8765). Use the exact address for the WebSocket origin check. Stop with Ctrl+C. For later runs repeat only the last command.

## Linux and macOS

From the cloned repository with Python 3.11+ and npm installed

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
python monitor.py
```

## How it works

One background sampler reads the host about once a second. Connected tabs share samples through bounded queues. The first CPU and network readings warm up the counters. React keeps history in memory until refresh. Assets are served locally. No external monitoring service is required.

Keep the server on loopback. It has no authentication and exposes process names and host information to local clients. Browser origin checks do not restrict native clients.

Run tests with `python -m unittest -v` using the virtual environment's Python.
