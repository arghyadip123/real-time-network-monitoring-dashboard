import os
import socket
import subprocess
import sys

import psutil


CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def get_current_ip():
    """Return the main IPv4 address used for outbound traffic."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(2)
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "Unavailable"


def get_host_name():
    try:
        return socket.gethostname()
    except OSError:
        return "Unavailable"


def _ping_command(host, count=1, timeout=2):
    if os.name == "nt":
        return ["ping", "-n", str(count), "-w", str(timeout * 1000), host]
    if sys.platform == "darwin":
        return ["ping", "-c", str(count), "-W", str(timeout * 1000), host]
    return ["ping", "-c", str(count), "-W", str(timeout), host]


def is_internet_connected(host="8.8.8.8"):
    try:
        completed = subprocess.run(
            _ping_command(host, count=1, timeout=2),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=5,
        )
        return completed.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _interface_for_ip(ip_address):
    for interface_name, addresses in psutil.net_if_addrs().items():
        for address in addresses:
            if address.family == socket.AF_INET and address.address == ip_address:
                return interface_name
    return "Unavailable"


def get_connected_network_name():
    """Return Wi-Fi SSID on Windows, otherwise return the active interface."""
    if os.name == "nt":
        try:
            completed = subprocess.run(
                ["netsh", "wlan", "show", "interfaces"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                creationflags=CREATE_NO_WINDOW,
                timeout=5,
            )
            for line in completed.stdout.splitlines():
                clean_line = line.strip()
                if clean_line.startswith("SSID") and "BSSID" not in clean_line:
                    return clean_line.split(":", 1)[1].strip() or "Unavailable"
        except (OSError, subprocess.SubprocessError, IndexError):
            pass

    return _interface_for_ip(get_current_ip())


def get_network_info():
    connected = is_internet_connected()
    return {
        "ip_address": get_current_ip(),
        "host_name": get_host_name(),
        "network_status": "Connected" if connected else "Disconnected",
        "network_name": get_connected_network_name(),
        "connected": connected,
    }
