import tempfile
import unittest
from pathlib import Path

from foursight.database import Database
from foursight.recommendations import rank_festival_recommendations
from foursight.service import FestivalAgentService
from foursight.user_preferences import empty_user_preference_profile
from foursight.user_preferences import rank_personas_from_answers


class FestivalRecommendationTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tempdir.name) / "recommendations.db")
        self.service = FestivalAgentService(self.db)
        self.festivals = [
            {
                "name": "참여 빛축제",
                "start_date": "2027-05-01",
                "end_date": "2027-05-03",
                "venue": "시민광장",
                "organizer": "문화재단",
                "description": "시민 참여 체험과 야간 공연",
                "source_url": "https://example.test/f1",
            },
            {
                "name": "안전 가족축제",
                "start_date": "2027-05-04",
                "end_date": "2027-05-05",
                "venue": "실내체육관",
                "organizer": "구청",
                "description": "가족 안전 체험과 실내 운영",
                "source_url": "https://example.test/f2",
            },
            {"name": "지역 장터축제", "venue": "시장", "description": "지역 시장 체험"},
            {"name": "거리 공연제", "venue": "거리", "description": "공연과 관광 홍보"},
            {"name": "기타 검색 축제", "description": "추가 검색 결과"},
        ]
        self.news = [
            {
                "title": "안전 가족축제 운영계획 발표",
                "source": "지역신문",
                "link": "https://example.test/n1",
                "related_festivals": ["안전 가족축제"],
            }
        ]

    def tearDown(self):
        self.db.close()
        self.tempdir.cleanup()

    def test_top_four_and_remaining_results_are_grounded_in_collected_festivals(self):
        profile = empty_user_preference_profile()
        recommendations = rank_festival_recommendations(self.festivals, self.news, profile)

        self.assertEqual(len(recommendations["recommended"]), 4)
        self.assertEqual(len(recommendations["other_results"]), 1)
        self.assertEqual([item["rank"] for item in recommendations["recommended"]], [1, 2, 3, 4])
        source_names = {festival["name"] for festival in self.festivals}
        self.assertEqual(
            {item["festival"]["name"] for item in recommendations["recommended"] + recommendations["other_results"]},
            source_names,
        )
        for item in recommendations["recommended"]:
            self.assertIn("등록 정보", item["reason"])
            self.assertIn("관련 기사", item["reason"])
            self.assertNotIn("예상 방문객", item["reason"])

    def test_multiple_festivals_require_an_explicit_selection_before_approval(self):
        briefing = self.service.create_briefing(news=self.news, festivals=self.festivals)

        with self.assertRaisesRegex(ValueError, "축제를 선택"):
            self.service.approve_briefing(briefing["id"], "담당자")

        selected = self.service.set_briefing_festival_selection(
            briefing["id"], ["안전 가족축제", "참여 빛축제"]
        )
        approved = self.service.approve_briefing(briefing["id"], "담당자")

        self.assertEqual(
            selected["payload"]["selected_festival_names"],
            ["안전 가족축제", "참여 빛축제"],
        )
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(len(approved["payload"]["selected_festival_names"]), 2)
        self.assertIn(
            "선택·승인 축제 | 안전 가족축제, 참여 빛축제",
            self.service.render_plan_content(approved),
        )

    def test_unknown_festival_cannot_be_selected(self):
        briefing = self.service.create_briefing(news=[], festivals=self.festivals)
        with self.assertRaisesRegex(ValueError, "검색 결과"):
            self.service.select_briefing_festival(briefing["id"], "없는 축제")

    def test_user_persona_priority_changes_the_recommendation_order(self):
        candidates = [
            {"name": "확장형 축제", "description": "관광 홍보 공연 유입 방문 거리", "venue": "광장"},
            {"name": "안정형 축제", "description": "안전 실내 운영 교통 예비 관리", "venue": "체육관"},
        ]
        boost_profile = {
            "completed": True,
            "ranking": rank_personas_from_answers(["boost"] * 6),
        }
        safe_profile = {
            "completed": True,
            "ranking": rank_personas_from_answers(["safe"] * 6),
        }

        boost_first = rank_festival_recommendations(candidates, [], boost_profile)["recommended"][0]
        safe_first = rank_festival_recommendations(candidates, [], safe_profile)["recommended"][0]

        self.assertEqual(boost_first["festival"]["name"], "확장형 축제")
        self.assertEqual(safe_first["festival"]["name"], "안정형 축제")


if __name__ == "__main__":
    unittest.main()
