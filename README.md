# Real-Time Network Monitoring & Packet Loss Analyzer

A professional local Python desktop application for monitoring network health in real time. It tracks internet speed, packet loss, ping, traffic usage, LAN devices, alerts, and daily logs from one dark Tkinter dashboard.

This project is designed as an interview-ready desktop application for companies such as TCS, Infosys, Wipro, and Cognizant.

## Features

- Modern dark Tkinter dashboard
- Splash/loading screen
- In-memory app icon
- Optional system tray support
- Start Monitoring, Stop Monitoring, Refresh, Export Logs, Tray, and About controls
- Real-time network information
- Current IP address, host name, internet status, and connected network name
- Internet speed test with cached recent values
- Download speed, upload speed, and ping
- Packet loss analyzer using ping packets to `8.8.8.8`
- Reliable Windows and Linux ping parsing
- Packet loss quality levels: Excellent, Good, Warning, Critical
- Live traffic monitor with automatic B/s, KB/s, MB/s, GB/s conversion
- Traffic trend logging for upload and download usage
- LAN device scanner using Scapy ARP scanning
- Device IP address, MAC address, host name, and online status
- Real-time matplotlib graphs
- Dynamic auto-scaling chart axes
- Latest 30 values retained for clean graph history
- Alert cooldown system to prevent popup spam
- Non-modal alert popups that do not freeze the dashboard
- Daily log files for packet loss, speed, device scans, traffic, and app events
- Export logs as a zip archive
- Clean shutdown handling

## Technologies Used

- Python
- Tkinter
- matplotlib
- psutil
- speedtest-cli
- scapy
- threading
- subprocess
- pystray and Pillow for optional system tray support

## Project Structure

```text
project_network/
|-- main.py
|-- requirements.txt
|-- README.md
|-- assets/
|   `-- .gitkeep
|-- logs/
|   `-- .gitkeep
|-- monitoring/
|   |-- __init__.py
|   |-- logger.py
|   |-- network_info.py
|   |-- packet_loss.py
|   |-- speed_monitor.py
|   `-- traffic_monitor.py
|-- scanner/
|   |-- __init__.py
|   `-- device_scanner.py
|-- ui/
|   |-- __init__.py
|   `-- dashboard.py
`-- utils/
    |-- __init__.py
    |-- alert_manager.py
    |-- app_assets.py
    |-- formatters.py
    `-- tray.py
```

## Installation Steps

### 1. Open the project folder

```powershell
cd C:\DDDD\project_network
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Activate the virtual environment

```powershell
.\.venv\Scripts\activate
```

### 4. Install dependencies

```powershell
pip install -r requirements.txt
```

### 5. Run the application

```powershell
python main.py
```

## How To Use

1. Click `Start Monitoring`.
2. Watch network status, speed, packet loss, traffic, and device information update automatically.
3. Click `Refresh` to force a fresh speed test, packet loss check, network info refresh, and LAN scan.
4. Click `Export Logs` to save all log files into a zip archive.
5. Click `About` to view project details.
6. Click `Tray` to hide the app to the system tray when tray support is available.
7. Click `Stop Monitoring` before closing if you want to pause checks manually.

## Screenshots

### Main Dashboard

![Dashboard](assets/dashboard.png)

### Graph Analytics

![Graphs](assets/graphs.png)

### High Ping Alert

![High Ping Alert](assets/high-ping-alert.png)

### Critical Packet Loss Alert

![Critical Packet Loss Alert](assets/critical-packet-loss-alert.png)




## Logs

The app automatically creates daily logs in the `logs/` folder.

Examples:

- `packet_loss_2026-05-16.txt`
- `speed_2026-05-16.txt`
- `device_2026-05-16.txt`
- `traffic_2026-05-16.txt`
- `app_2026-05-16.txt`

## Troubleshooting

### Scapy device scanning does not show devices

On Windows, Scapy ARP scanning may require:

- Running the app as Administrator
- Installing Npcap from `https://npcap.com/`
- Allowing Python through the firewall

### Speed test is slow

The speed test uses real internet test servers. It can take several seconds, so the app runs it in a background thread and shows a loading status while testing.

### System tray button is disabled

Install the optional tray dependencies:

```powershell
pip install pystray Pillow
```

Then restart the app.

### Tkinter is missing

Install Python from `https://www.python.org/downloads/` and make sure the standard Tcl/Tk components are included.

## Future Improvements

- Add CSV export for chart history
- Add custom ping target selection
- Add dark/light theme toggle
- Add historical analytics dashboard
- Add notification sounds
- Add device vendor lookup from MAC addresses

## Interview Talking Points

- Uses threading so the desktop UI remains responsive
- Uses Scapy ARP scanning for real LAN device discovery
- Uses daily log rotation for clean operational records
- Uses alert cooldowns to avoid popup spam
- Uses matplotlib line reuse to reduce graph flickering
- Uses modular architecture with separate UI, monitoring, scanner, and utility layers
