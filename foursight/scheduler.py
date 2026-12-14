import threading
from datetime import datetime, timedelta
from typing import Callable, Optional


def seconds_until_next_run(hour: int, minute: int = 0, now: Optional[datetime] = None) -> int:
    current = now or datetime.now().astimezone()
    target = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= current:
        target += timedelta(days=1)
    return int((target - current).total_seconds())


class DailyScheduler:
    """Small cross-platform daily scheduler for the long-running app process."""

    def __init__(self, job: Callable[[], object], hour: int = 8, minute: int = 0):
        if not 0 <= hour <= 23 or not 0 <= minute <= 59:
            raise ValueError("hour/minute out of range")
        self.job = job
        self.hour = hour
        self.minute = minute
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="4SightMorningScheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join()

    def _run(self) -> None:
        while not self._stop.wait(seconds_until_next_run(self.hour, self.minute)):
            if self._stop.is_set():
                break
            try:
                self.job()
            except Exception as error:
                print(f"4Sight scheduled briefing failed: {error}")
