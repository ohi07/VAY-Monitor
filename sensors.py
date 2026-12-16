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
            [executable, "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total,power.draw,fan.speed",
             "--format=csv,noheader,nounits"],
            text=True, errors="replace", timeout=2, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return []
    devices = []
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) in (5, 7):
            name, load, temp, used, total = row[:5]
            watts, fan = row[5:] or (None, None)
            devices.append(dict(name=name, load=number(load), temp=number(temp),
                                used=number(used), total=number(total),
                                watts=number(watts), fan=number(fan)))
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


def drive_health():
    """Read Windows storage-provider status without requesting elevation."""
    if sys.platform != "win32":
        return []
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return []
    pythoncom.CoInitialize()
    try:
        service = win32com.client.GetObject(r"winmgmts:\\.\root\Microsoft\Windows\Storage")
        rows = service.ExecQuery("SELECT DeviceId, HealthStatus FROM MSFT_PhysicalDisk")
        labels = {0: "Healthy", 1: "Warning", 2: "Unhealthy"}
        return [{"id": str(row.DeviceId), "status": labels.get(row.HealthStatus, "Unknown")}
                for row in rows]
    except pythoncom.com_error:
        return []
    finally:
        pythoncom.CoUninitialize()
