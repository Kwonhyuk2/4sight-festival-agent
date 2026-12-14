import tempfile
import threading
import unittest
from pathlib import Path

from foursight.app import AppController
from foursight.database import Database
from foursight.service import FestivalAgentService


class ThreadedHttpDatabaseTest(unittest.TestCase):
    def test_controller_state_can_run_in_request_thread(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = Database(Path(tmp) / "threaded.db")
            service = FestivalAgentService(database)
            service.create_briefing([])
            controller = AppController(service)
            result = {}

            def request_thread():
                try:
                    result["state"] = controller.state()
                except Exception as error:
                    result["error"] = error

            worker = threading.Thread(target=request_thread)
            worker.start()
            worker.join()

            self.assertNotIn("error", result)
            self.assertEqual(result["state"]["company"], "4Sight")
            database.close()


if __name__ == "__main__":
    unittest.main()
