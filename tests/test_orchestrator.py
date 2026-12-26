import tempfile
import unittest
from pathlib import Path

from foursight.database import Database
from foursight.orchestrator import ConversationOrchestrator
from foursight.service import FestivalAgentService


class OrchestratorTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tempdir.name) / "test.db")
        self.service = FestivalAgentService(self.db)
        self.orchestrator = ConversationOrchestrator(self.service)
        self.briefing = self.service.create_briefing(news=[])

    def tearDown(self):
        self.db.close()
        self.tempdir.cleanup()

    def test_chat_can_show_latest_briefing(self):
        response = self.orchestrator.handle("오늘 아침 브리핑 보여줘")

        self.assertEqual(response["action"], "show_briefing")
        self.assertEqual(response["data"]["id"], self.briefing["id"])

    def test_briefing_analysis_returns_four_grounded_persona_answers(self):
        response = self.orchestrator.handle("오늘 아침 브리핑 보여줘")

        personas = response["personas"]
        self.assertEqual([item["id"] for item in personas], ["achiever", "optimizer", "creator", "guardian"])
        self.assertEqual(
            [item["title"] for item in personas],
            ["성과 추구형", "실속 중심형", "경험 창출형", "안정 운영형"],
        )
        self.assertEqual([item["english"] for item in personas], ["Achiever", "Optimizer", "Creator", "Guardian"])
        for item in personas:
            self.assertEqual(item["briefing_id"], self.briefing["id"])
            self.assertTrue(item["focus"])
            self.assertTrue(item["answer"])
        self.assertIn("수치 예측은 보류", personas[0]["answer"])
        self.assertIn("500만원", personas[1]["answer"])
        self.assertIn("승인", personas[3]["answer"])

    def test_chat_approval_requires_explicit_briefing_id(self):
        response = self.orchestrator.handle("승인해줘")

        self.assertEqual(response["action"], "clarify")
        self.assertIn("번호", response["message"])

    def test_negated_approval_never_approves(self):
        variants = (
            "승인하지 마",
            "승인은 안 해",
            "승인 취소",
            "승인하지는 마",
            "승인하면 안 돼",
        )
        for phrase in variants:
            response = self.orchestrator.handle(f"브리핑 {self.briefing['id']} {phrase}")
            self.assertNotEqual(response["action"], "approved", phrase)
            self.assertEqual(self.service.get_briefing(self.briefing["id"])["status"], "pending", phrase)

    def test_chat_can_approve_and_generate_plan(self):
        response = self.orchestrator.handle(f"브리핑 {self.briefing['id']} 승인하고 기획서 만들어줘")

        self.assertEqual(response["action"], "plan_created")
        self.assertEqual(response["data"]["briefing_id"], self.briefing["id"])


if __name__ == "__main__":
    unittest.main()
