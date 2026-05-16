from datetime import datetime
from pathlib import Path
import threading
import zipfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = PROJECT_ROOT / "logs"


class AppLogger:
    """Daily text logger used by the monitoring modules."""

    def __init__(self, log_dir=LOG_DIR):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()

    def write(self, category, message):
        log_file = self._daily_log_file(category)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.lock:
            with log_file.open("a", encoding="utf-8") as file:
                file.write(f"[{timestamp}] {message}\n")

    def export_logs(self, destination):
        destination = Path(destination)
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            for log_file in self.log_dir.glob("*.txt"):
                archive.write(log_file, arcname=log_file.name)
        return destination

    def _daily_log_file(self, category):
        today = datetime.now().strftime("%Y-%m-%d")
        clean_name = category.replace("_logs.txt", "").replace(".txt", "")
        clean_name = clean_name.replace(" ", "_").lower()
        return self.log_dir / f"{clean_name}_{today}.txt"
