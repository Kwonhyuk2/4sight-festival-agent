import tempfile
import unittest
from pathlib import Path

from foursight.app import AppController, Runtime
from foursight.database import Database
from foursight.service import FestivalAgentService


class AppControllerTest(unittest.TestCase):
    def test_state_and_chat_expose_workflow(self):
        with tempfile.TemporaryDirectory() as tempdir:
            db = Database(Path(tempdir) / "test.db")
            service = FestivalAgentService(db)
            briefing = service.create_briefing(news=[])
            app = AppController(service)

            state = app.state()
            chat = app.chat({"message": "오늘 아침 브리핑 보여줘"})

            self.assertEqual(state["company"], "4Sight")
            self.assertEqual(state["briefings"][0]["id"], briefing["id"])
            self.assertEqual(chat["action"], "show_briefing")
            db.close()

    def test_runtime_merges_optional_event_conditions_without_mutating_defaults(self):
        with tempfile.TemporaryDirectory() as tempdir:
            runtime = Runtime(Path(tempdir) / "test.db")
            try:
                original = dict(runtime.default_input["request"])
                unchanged = runtime.build_morning_request()
                request = runtime.build_morning_request(
                    {
                        "event_purpose": "지역 상권 활성화",
                        "participant_min": 200,
                        "participant_max": 300,
                        "budget_min": 8_000_000,
                        "budget_max": 12_000_000,
                        "event_start": "2027-05-01",
                        "event_end": "2027-05-03",
                    }
                )

                self.assertNotIn("budget", unchanged)
                self.assertNotIn("region", unchanged)
                self.assertEqual(unchanged["capacity_per_session"], 0)
                self.assertEqual(runtime.default_input["request"], original)
                self.assertEqual(request["event_purpose"], "지역 상권 활성화")
                self.assertEqual(request["theme"], "지역 상권 활성화")
                self.assertEqual(request["participant_min"], 200)
                self.assertEqual(request["participant_max"], 300)
                self.assertEqual(request["capacity_per_session"], 300)
                self.assertEqual(request["sessions"], 1)
                self.assertEqual(request["budget_min"], 8_000_000)
                self.assertEqual(request["budget_max"], 12_000_000)
                self.assertEqual(request["budget"], 12_000_000)
                self.assertEqual(request["event_start"], "2027-05-01")
                self.assertEqual(request["event_end"], "2027-05-03")
                self.assertEqual(request["event_period"], "2027-05-01 ~ 2027-05-03")
            finally:
                runtime.database.close()


if __name__ == "__main__":
    unittest.main()
