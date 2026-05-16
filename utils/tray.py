import threading

from utils.app_assets import create_tray_icon_image


class SystemTrayManager:
    """Optional system tray integration using pystray."""

    def __init__(self, show_callback, quit_callback):
        self.show_callback = show_callback
        self.quit_callback = quit_callback
        self.icon = None
        self.thread = None
        self.available = False

    def start(self):
        try:
            import pystray
        except ImportError:
            return False

        image = create_tray_icon_image()
        if image is None:
            return False

        menu = pystray.Menu(
            pystray.MenuItem("Show Dashboard", self._show),
            pystray.MenuItem("Exit", self._quit),
        )
        self.icon = pystray.Icon(
            "network_monitor",
            image,
            "Network Monitoring Analyzer",
            menu,
        )
        self.thread = threading.Thread(target=self._run_icon, daemon=True)
        self.thread.start()
        self.available = True
        return True

    def stop(self):
        if self.icon:
            self.icon.stop()
            self.icon = None

    def _show(self, icon=None, item=None):
        self.show_callback()

    def _quit(self, icon=None, item=None):
        self.quit_callback()

    def _run_icon(self):
        try:
            self.icon.run()
        except Exception:
            self.available = False
