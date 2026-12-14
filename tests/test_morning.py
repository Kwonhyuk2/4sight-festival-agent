import tempfile
import unittest
from pathlib import Path
from xml.etree.ElementTree import ParseError

from foursight.database import Database
from foursight.morning import run_morning_briefing
from foursight.service import FestivalAgentService


class FakeNewsCollector:
    def collect(self):
        return [{"title": "테스트 뉴스", "link": "https://example.test", "published_at": "2026-12-14", "source": "테스트"}]


class FakeFestivalCollector:
    def collect_public_standard(self, region=None, limit=100):
        return [{"name": "공공축제", "address": f"{region} 테스트구", "source_type": "public_standard_json"}]


class FailingCollector:
    def collect(self):
        raise OSError("news unavailable")

    def collect_public_standard(self, region=None, limit=100):
        raise TimeoutError("festival unavailable")


class MalformedNewsCollector:
    def collect(self):
        raise ParseError("malformed RSS")


class MorningBriefingTest(unittest.TestCase):
    def test_morning_job_collects_news_and_creates_pending_briefing(self):
        with tempfile.TemporaryDirectory() as tempdir:
            db = Database(Path(tempdir) / "test.db")
            service = FestivalAgentService(db)
            briefing = run_morning_briefing(
                service,
                FakeNewsCollector(),
                festivals=[{"name": "테스트축제", "source_url": "https://data.test"}],
                request={"region": "서울", "theme": "가족 체험", "target_audience": "가족", "capacity_per_session": 20, "sessions": 4, "budget": 5_000_000},
                analogs=[{"program_attendance": 60, "target_audience": "가족", "source": "운영대장"}],
            )
            self.assertEqual(briefing["status"], "pending")
            self.assertEqual(len(briefing["payload"]["news"]), 1)
            db.close()

    def test_morning_job_can_collect_public_festival_records(self):
        with tempfile.TemporaryDirectory() as tempdir:
            db = Database(Path(tempdir) / "test.db")
            service = FestivalAgentService(db)
            briefing = run_morning_briefing(
                service,
                FakeNewsCollector(),
                festivals=[{"name": "설정 파일 축제"}],
                request={"region": "서울", "theme": "가족 체험", "target_audience": "가족", "capacity_per_session": 20, "sessions": 4, "budget": 5_000_000},
                analogs=[],
                festival_collector=FakeFestivalCollector(),
            )

            self.assertEqual(briefing["payload"]["festivals"][0]["name"], "공공축제")
            self.assertEqual(briefing["payload"]["festivals"][0]["source_type"], "public_standard_json")
            db.close()

    def test_collector_failures_create_degraded_briefing_with_per_source_errors(self):
        with tempfile.TemporaryDirectory() as tempdir:
            db = Database(Path(tempdir) / "test.db")
            service = FestivalAgentService(db)
            briefing = run_morning_briefing(
                service,
                FailingCollector(),
                festivals=[{"name": "설정 파일 축제"}],
                request={"region": "서울", "target_audience": "가족", "capacity_per_session": 20, "sessions": 4},
                analogs=[],
                festival_collector=FailingCollector(),
            )

            self.assertEqual(briefing["status"], "pending")
            self.assertEqual(briefing["payload"]["festivals"][0]["name"], "설정 파일 축제")
            self.assertEqual(set(briefing["payload"]["source_errors"]), {"news", "festivals"})
            self.assertEqual(briefing["payload"]["agents"]["market"]["status"], "degraded")
            db.close()

    def test_malformed_rss_creates_degraded_briefing(self):
        with tempfile.TemporaryDirectory() as tempdir:
            db = Database(Path(tempdir) / "test.db")
            service = FestivalAgentService(db)
            briefing = run_morning_briefing(
                service,
                MalformedNewsCollector(),
                festivals=[],
                request={"region": "서울", "target_audience": "가족", "capacity_per_session": 20, "sessions": 4},
                analogs=[],
            )
            self.assertEqual(briefing["payload"]["source_errors"]["news"]["type"], "ParseError")
            self.assertEqual(briefing["payload"]["agents"]["market"]["status"], "degraded")
            db.close()


if __name__ == "__main__":
    unittest.main()
