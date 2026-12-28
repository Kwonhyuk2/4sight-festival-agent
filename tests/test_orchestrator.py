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
        self.assertEqual([item["id"] for item in personas], ["boost", "buddy", "lumi", "safe"])
        self.assertEqual(
            [item["title"] for item in personas],
            ["부스트", "버디", "루미", "세이프"],
        )
        self.assertEqual([item["type"] for item in personas], ["도전자", "현실주의자", "상상가", "수호자"])
        self.assertEqual(
            [item["thinking"] for item in personas],
            ["확장적 사고", "논리적 사고", "창의적 사고", "예방적 사고"],
        )
        for item in personas:
            self.assertEqual(item["briefing_id"], self.briefing["id"])
            self.assertTrue(item["question"])
            self.assertTrue(item["evidence"])
            self.assertEqual(len(item["steps"]), 4)
            self.assertTrue(item["criterion"])
            self.assertTrue(item["answer"])
        self.assertIn("수치 예측은 보류", personas[0]["answer"])
        self.assertIn("500만원", personas[1]["answer"])
        self.assertIn("승인", personas[3]["answer"])

    def test_persona_master_data_can_be_changed_and_persists(self):
        definitions = self.service.get_persona_definitions()
        definitions[0]["question"] = "우리 지역의 잠재 참여자를 더 찾을 수 있을까?"

        saved = self.service.save_persona_definitions(definitions)
        reloaded_service = FestivalAgentService(self.db)
        reloaded = reloaded_service.get_persona_definitions()

        self.assertEqual(saved[0]["question"], "우리 지역의 잠재 참여자를 더 찾을 수 있을까?")
        self.assertEqual(reloaded[0]["question"], "우리 지역의 잠재 참여자를 더 찾을 수 있을까?")
        response = ConversationOrchestrator(reloaded_service).handle("오늘 아침 브리핑 보여줘")
        self.assertEqual(response["personas"][0]["question"], "우리 지역의 잠재 참여자를 더 찾을 수 있을까?")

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
