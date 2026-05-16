import os
import re
import subprocess
import sys


CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _ping_command(host, count=4, timeout=2):
    if os.name == "nt":
        return ["ping", "-n", str(count), "-w", str(timeout * 1000), host]
    if sys.platform == "darwin":
        return ["ping", "-c", str(count), "-W", str(timeout * 1000), host]
    return ["ping", "-c", str(count), "-W", str(timeout), host]


def _classify_loss(loss_percent):
    if loss_percent <= 2:
        return "Excellent"
    if loss_percent <= 5:
        return "Good"
    if loss_percent <= 10:
        return "Warning"
    return "Critical"


def _parse_ping_output(output, requested_count):
    sent = requested_count
    received = 0
    lost = requested_count
    average_ping = None

    percent_loss = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:packet\s*)?loss", output, re.IGNORECASE)
    windows_packets = re.search(
        r"Sent\s*=\s*(\d+),\s*Received\s*=\s*(\d+),\s*Lost\s*=\s*(\d+)",
        output,
        re.IGNORECASE,
    )
    unix_packets = re.search(
        r"(\d+)\s+packets transmitted,\s+(\d+)\s+(?:packets\s+)?(?:received|recv)",
        output,
        re.IGNORECASE,
    )

    if windows_packets:
        sent = int(windows_packets.group(1))
        received = int(windows_packets.group(2))
        lost = int(windows_packets.group(3))
    elif unix_packets:
        sent = int(unix_packets.group(1))
        received = int(unix_packets.group(2))
        lost = max(sent - received, 0)
    elif percent_loss:
        loss_value = float(percent_loss.group(1))
        sent = requested_count
        lost = round((loss_value / 100) * sent)
        received = max(sent - lost, 0)
    else:
        reply_count = len(re.findall(r"(?:reply from|bytes from|time[=<])", output, re.IGNORECASE))
        if reply_count:
            sent = requested_count
            received = min(reply_count, sent)
            lost = max(sent - received, 0)

    windows_average = re.search(r"Average\s*=\s*(\d+(?:\.\d+)?)\s*ms", output, re.IGNORECASE)
    unix_average = re.search(r"(?:rtt|round-trip).*?=\s*[\d.]+/([\d.]+)/[\d.]+", output, re.IGNORECASE)
    single_time = re.search(r"time[=<]\s*([\d.]+)\s*ms", output, re.IGNORECASE)

    if windows_average:
        average_ping = float(windows_average.group(1))
    elif unix_average:
        average_ping = float(unix_average.group(1))
    elif single_time:
        average_ping = float(single_time.group(1))

    loss_percent = (lost / sent) * 100 if sent else 100
    if percent_loss:
        loss_percent = float(percent_loss.group(1))

    return sent, received, lost, average_ping, loss_percent


def analyze_packet_loss(host="8.8.8.8", count=4, timeout=2):
    """Ping a target and return packet loss details."""
    try:
        completed = subprocess.run(
            _ping_command(host, count=count, timeout=timeout),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            creationflags=CREATE_NO_WINDOW,
            timeout=max(count * timeout + 4, 8),
        )
        output = f"{completed.stdout}\n{completed.stderr}"
        sent, received, lost, average_ping, loss_percent = _parse_ping_output(output, count)
    except (OSError, subprocess.SubprocessError):
        sent, received, lost, average_ping, loss_percent = count, 0, count, None, 100

    return {
        "target": host,
        "sent": sent,
        "received": received,
        "lost": lost,
        "loss_percent": round(loss_percent, 2),
        "average_ping": average_ping,
        "quality": _classify_loss(loss_percent),
    }
