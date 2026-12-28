import tempfile
import unittest
from pathlib import Path

from foursight.database import Database
from foursight.orchestrator import ConversationOrchestrator
from foursight.service import FestivalAgentService
from foursight.user_preferences import (
    USER_PREFERENCE_QUESTIONS,
    rank_personas_from_answers,
)


class UserPreferenceTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tempdir.name) / "preferences.db")
        self.service = FestivalAgentService(self.db)

    def tearDown(self):
        self.db.close()
        self.tempdir.cleanup()

    def test_six_questions_map_every_answer_to_one_of_four_personas(self):
        self.assertEqual(len(USER_PREFERENCE_QUESTIONS), 6)
        self.assertEqual(
            [question["text"] for question in USER_PREFERENCE_QUESTIONS[:3]],
            [
                "행사 성공을 판단할 때 가장 중요한 것은?",
                "예산에 여유가 있다면 어디에 투자하시겠습니까?",
                "대안이 비슷할 때 무엇을 우선하나요?",
            ],
        )
        for question in USER_PREFERENCE_QUESTIONS:
            self.assertEqual(len(question["options"]), 4)
            self.assertEqual(
                {option["persona_id"] for option in question["options"]},
                {"boost", "buddy", "lumi", "safe"},
            )

    def test_answers_produce_a_stable_first_to_fourth_priority(self):
        ranking = rank_personas_from_answers(
            ["boost", "buddy", "lumi", "safe", "boost", "buddy"]
        )

        self.assertEqual([item["persona_id"] for item in ranking], ["buddy", "boost", "safe", "lumi"])
        self.assertEqual([item["rank"] for item in ranking], [1, 2, 3, 4])
        self.assertEqual([item["score"] for item in ranking], [2, 2, 1, 1])
        self.assertEqual(ranking[0]["tie_break"], "동점 시 뒤쪽 질문의 최근 선택을 우선")

    def test_saved_answers_persist_and_reorder_future_briefing_personas(self):
        answers = ["safe", "safe", "buddy", "lumi", "boost", "safe"]
        saved = self.service.save_user_preference_answers(answers)
        briefing = self.service.create_briefing(news=[])
        response = ConversationOrchestrator(self.service).handle("오늘 아침 브리핑 보여줘")

        self.assertTrue(saved["completed"])
        self.assertEqual(saved["ranking"][0]["persona_id"], "safe")
        self.assertEqual(self.service.get_user_preference_profile()["answers"], answers)
        self.assertEqual(response["personas"][0]["id"], "safe")
        self.assertEqual([item["rank"] for item in response["personas"]], [1, 2, 3, 4])
        self.assertEqual(response["personas"][0]["briefing_id"], briefing["id"])

    def test_incomplete_or_unknown_answers_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "6개"):
            self.service.save_user_preference_answers(["boost"])
        with self.assertRaisesRegex(ValueError, "유효하지"):
            self.service.save_user_preference_answers(
                ["boost", "buddy", "lumi", "safe", "boost", "unknown"]
            )


if __name__ == "__main__":
    unittest.main()
