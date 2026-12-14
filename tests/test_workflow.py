import tempfile
import threading
import unittest
from datetime import timedelta
from pathlib import Path

from foursight.database import Database
from foursight.service import FestivalAgentService, kst_timezone


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tempdir.name) / "test.db")
        self.service = FestivalAgentService(self.db)

    def tearDown(self):
        self.db.close()
        self.tempdir.cleanup()

    def test_korean_time_zone_needs_no_platform_database(self):
        self.assertEqual(kst_timezone().utcoffset(None), timedelta(hours=9))

    def sample_news(self):
        return [
            {
                "title": "지역 야간 문화행사 확대",
                "link": "https://example.test/news/1",
                "published_at": "2026-12-14T06:00:00+09:00",
                "source": "테스트뉴스",
            }
        ]

    def test_plan_cannot_be_created_before_briefing_approval(self):
        briefing = self.service.create_briefing(news=self.sample_news())

        with self.assertRaisesRegex(ValueError, "승인"):
            self.service.create_plan(briefing["id"])

    def test_approved_briefing_creates_traceable_plan(self):
        briefing = self.service.create_briefing(news=self.sample_news())
        approved = self.service.approve_briefing(briefing["id"], "행사기획 담당자")
        plan = self.service.create_plan(approved["id"])

        self.assertEqual(approved["status"], "approved")
        self.assertEqual(plan["briefing_id"], briefing["id"])
        self.assertIn("근거", plan["content"])
        self.assertIn("승인", plan["content"])

    def test_approval_is_immutable_and_requires_nonempty_approver(self):
        briefing = self.service.create_briefing(news=[])
        with self.assertRaises(ValueError):
            self.service.approve_briefing(briefing["id"], "  ")

        first = self.service.approve_briefing(briefing["id"], "최초 승인자")
        second = self.service.approve_briefing(briefing["id"], "변경 시도자")
        self.assertEqual(second["approved_by"], "최초 승인자")
        self.assertEqual(second["approved_at"], first["approved_at"])

    def test_concurrent_plan_creation_is_idempotent(self):
        briefing = self.service.create_briefing(news=[])
        self.service.approve_briefing(briefing["id"], "담당자")
        results = []
        errors = []

        def create():
            try:
                results.append(self.service.create_plan(briefing["id"]))
            except Exception as error:
                errors.append(error)

        workers = [threading.Thread(target=create) for _ in range(4)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()

        self.assertEqual(errors, [])
        self.assertEqual(len({plan["id"] for plan in results}), 1)

    def test_briefing_combines_market_data_forecast_and_planning_agents(self):
        briefing = self.service.create_briefing(
            news=self.sample_news(),
            festivals=[
                {"name": "별빛축제", "venue": "시민공원", "description": "가족 야간 체험", "source_url": "https://data.test/1"},
                {"name": "겨울빛축제", "venue": "문화광장", "description": "야간 조명", "source_url": "https://data.test/2"},
            ],
            request={
                "region": "서울",
                "theme": "가족 야간 문화 체험",
                "target_audience": "가족",
                "capacity_per_session": 20,
                "sessions": 4,
                "budget": 5_000_000,
            },
            analogs=[
                {"program_attendance": 55, "target_audience": "가족", "source": "운영대장 A"},
                {"program_attendance": 72, "target_audience": "가족", "source": "운영대장 B"},
            ],
        )

        self.assertEqual(briefing["payload"]["forecast"]["status"], "estimated")
        self.assertEqual(set(briefing["payload"]["agents"]), {"market", "demand", "planner", "risk"})

        self.service.approve_briefing(briefing["id"], "행사기획 담당자")
        plan = self.service.create_plan(briefing["id"])
        self.assertIn("대안 A", plan["content"])
        self.assertIn("대안 B", plan["content"])
        self.assertIn("예산 상한", plan["content"])
        self.assertIn("수용 한도", plan["content"])


if __name__ == "__main__":
    unittest.main()
