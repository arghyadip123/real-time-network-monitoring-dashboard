import queue
import threading
import time


class AlertManager:
    """Throttle alerts in a background thread before they reach the UI."""

    def __init__(self, delivery_callback, default_cooldown=60):
        self.delivery_callback = delivery_callback
        self.default_cooldown = default_cooldown
        self.alert_queue = queue.Queue()
        self.stop_event = threading.Event()
        self.last_alert_times = {}
        self.worker = threading.Thread(target=self._run, daemon=True)
        self.worker.start()

    def notify(self, key, title, message, severity="warning", cooldown=None):
        """Queue an alert request without blocking monitoring or the GUI."""
        self.alert_queue.put(
            {
                "key": key,
                "title": title,
                "message": message,
                "severity": severity,
                "cooldown": cooldown or self.default_cooldown,
            }
        )

    def stop(self):
        self.stop_event.set()
        self.alert_queue.put(None)

    def _run(self):
        while not self.stop_event.is_set():
            item = self.alert_queue.get()
            if item is None:
                break

            now = time.time()
            key = item["key"]
            last_time = self.last_alert_times.get(key, 0)

            if now - last_time < item["cooldown"]:
                continue

            self.last_alert_times[key] = now
            self.delivery_callback(item)
