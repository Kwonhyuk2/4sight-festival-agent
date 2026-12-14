import tempfile
import unittest
from pathlib import Path

from foursight.app import AppController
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


if __name__ == "__main__":
    unittest.main()
