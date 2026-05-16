import time

import psutil

from utils.formatters import format_bytes, format_rate, trend_label


class TrafficMonitor:
    """Track total traffic and per-second upload/download usage."""

    def __init__(self):
        counters = psutil.net_io_counters()
        self.last_sent = counters.bytes_sent
        self.last_recv = counters.bytes_recv
        self.last_time = time.time()
        self.last_upload_rate = 0
        self.last_download_rate = 0

    def get_traffic(self):
        """Return total traffic plus current upload/download rates."""
        counters = psutil.net_io_counters()
        current_time = time.time()
        elapsed = max(current_time - self.last_time, 0.001)

        upload_rate = (counters.bytes_sent - self.last_sent) / elapsed
        download_rate = (counters.bytes_recv - self.last_recv) / elapsed

        upload_rate = max(upload_rate, 0)
        download_rate = max(download_rate, 0)
        upload_trend = trend_label(upload_rate, self.last_upload_rate)
        download_trend = trend_label(download_rate, self.last_download_rate)

        self.last_sent = counters.bytes_sent
        self.last_recv = counters.bytes_recv
        self.last_time = current_time
        self.last_upload_rate = upload_rate
        self.last_download_rate = download_rate

        return {
            "bytes_sent": counters.bytes_sent,
            "bytes_received": counters.bytes_recv,
            "bytes_sent_text": format_bytes(counters.bytes_sent),
            "bytes_received_text": format_bytes(counters.bytes_recv),
            "upload_rate_bps": upload_rate,
            "download_rate_bps": download_rate,
            "upload_usage": format_rate(upload_rate),
            "download_usage": format_rate(download_rate),
            "upload_trend": upload_trend,
            "download_trend": download_trend,
        }
