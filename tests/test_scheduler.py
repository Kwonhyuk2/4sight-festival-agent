import unittest
from datetime import datetime

from foursight.scheduler import DailyScheduler, seconds_until_next_run


class SchedulerTest(unittest.TestCase):
    def test_schedules_same_day_when_target_is_ahead(self):
        now = datetime(2026, 12, 14, 7, 30, 0)
        self.assertEqual(seconds_until_next_run(8, 0, now), 30 * 60)

    def test_schedules_next_day_when_target_has_passed(self):
        now = datetime(2026, 12, 14, 8, 30, 0)
        self.assertEqual(seconds_until_next_run(8, 0, now), 23 * 60 * 60 + 30 * 60)
    def test_stop_waits_without_timeout_for_active_job(self):
        class FakeThread:
            timeout = "unset"

            def is_alive(self):
                return True

            def join(self, timeout=None):
                self.timeout = timeout

        scheduler = DailyScheduler(lambda: None)
        scheduler._thread = FakeThread()
        scheduler.stop()
        self.assertIsNone(scheduler._thread.timeout)

    def test_stop_observed_after_wait_prevents_job_start(self):
        calls = []

        class StopAfterWait:
            def wait(self, timeout):
                return False

            def is_set(self):
                return True

        scheduler = DailyScheduler(lambda: calls.append("ran"))
        scheduler._stop = StopAfterWait()
        scheduler._run()
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
