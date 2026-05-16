import time


class SpeedTestMonitor:
    """Run speed tests in the background and cache recent values."""

    def __init__(self, cache_seconds=90):
        self.cache_seconds = cache_seconds
        self.last_result = None
        self.last_run_time = 0

    def run(self, force=False):
        now = time.time()
        if (
            not force
            and self.last_result
            and now - self.last_run_time < self.cache_seconds
        ):
            cached_result = dict(self.last_result)
            cached_result["cached"] = True
            return cached_result

        result = run_speed_test()
        result["cached"] = False

        if not result["error"]:
            self.last_result = dict(result)
            self.last_run_time = now

        return result


def run_speed_test():
    """Run speedtest-cli and return speeds in Mbps."""
    try:
        import speedtest
    except ImportError:
        return {
            "download_mbps": 0.0,
            "upload_mbps": 0.0,
            "ping_ms": None,
            "error": "speedtest-cli is not installed",
        }

    try:
        tester = speedtest.Speedtest(timeout=20)
        tester.get_best_server()
        download_mbps = tester.download() / 1_000_000
        upload_mbps = tester.upload(pre_allocate=False) / 1_000_000
        ping_ms = tester.results.ping
        return {
            "download_mbps": round(download_mbps, 2),
            "upload_mbps": round(upload_mbps, 2),
            "ping_ms": round(ping_ms, 2),
            "error": None,
        }
    except Exception as exc:
        return {
            "download_mbps": 0.0,
            "upload_mbps": 0.0,
            "ping_ms": None,
            "error": str(exc),
        }
