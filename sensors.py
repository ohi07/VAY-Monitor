"""Optional hardware readings. A missing value is never reported as zero."""
import csv
import math
import shutil
import subprocess
import sys

import psutil


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def nvidia():
    executable = shutil.which("nvidia-smi")
    if not executable:
        return []
    try:
        output = subprocess.check_output(
            [executable, "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            text=True, errors="replace", timeout=2, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return []
    devices = []
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) == 5:
            name, load, temp, used, total = row
            devices.append(dict(name=name, load=number(load), temp=number(temp),
                                used=number(used), total=number(total)))
    return devices


def windows_cpu():
    """Use LibreHardwareMonitor's optional WMI provider on Windows."""
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return None
    pythoncom.CoInitialize()
    try:
        service = win32com.client.GetObject(r"winmgmts:\\.\root\LibreHardwareMonitor")
        rows = service.ExecQuery("SELECT * FROM Sensor WHERE SensorType='Temperature'")
        values = [number(row.Value) for row in rows
                  if str(row.Name).lower().startswith("cpu")
                  and "max" not in str(row.Name).lower()]
        return max((v for v in values if v is not None), default=None)
    except pythoncom.com_error:
        return None
    finally:
        pythoncom.CoUninitialize()


def cpu_temperature():
    if sys.platform == "win32":
        return windows_cpu()
    try:
        groups = getattr(psutil, "sensors_temperatures", dict)()
    except (OSError, psutil.Error):
        return None
    values = [number(sensor.current) for name, sensors in groups.items()
              if name.lower() in {"coretemp", "k10temp", "zenpower", "cpu_thermal", "cpu-thermal"}
              for sensor in sensors]
    return max((v for v in values if v is not None), default=None)
