import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from foursight.app import Runtime


class VerifiedSnapshotTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.runtime = Runtime(Path(folder.name) / "app.db")
        self.addCleanup(self.runtime.database.close)
        self.service = self.runtime.service

    def test_import_once_and_keep_approval_gate(self):
        old = self.service.create_briefing(news=[])
        self.service.approve_briefing(old["id"], "기존 승인자")
        plan = self.service.create_plan(old["id"])
        self.service.db.execute("UPDATE briefings SET created_at = ? WHERE id = ?", ("2026-12-31", old["id"]))
        briefing = self.runtime.ensure_verified_snapshot()
        self.assertEqual(briefing, self.runtime.ensure_verified_snapshot())
        self.assertEqual(len(self.service.list_briefings()), 2)
        self.assertEqual(self.service.list_plans(), [plan])
        self.assertEqual(briefing["status"], "pending")
        self.assertEqual(briefing["payload"]["data_mode"], "live")
        self.assertEqual(briefing["payload"]["forecast"]["status"], "insufficient_data")
        self.assertEqual(briefing["payload"]["forecast"]["capacity"], 0)
        self.assertEqual(len(briefing["payload"]["news"]), 3)
        self.assertEqual(len(briefing["payload"]["festivals"]), 3)
        with self.assertRaises(ValueError):
            self.service.create_plan(briefing["id"])
        self.service.select_briefing_festival(briefing["id"], "평창송어축제")
        self.service.approve_briefing(briefing["id"], "격리 테스트 승인자")
        approved_plan = self.service.create_plan(briefing["id"])["content"]
        self.assertIn("2027-01-08 ~ 2027-02-09", approved_plan)
        self.assertIn("idxno=71301", approved_plan)
        self.assertIn("festival700.or.kr/board/view", approved_plan)
        self.assertNotIn("idxno=71065", approved_plan)
        self.assertNotIn("20261221515645", approved_plan)
        self.assertIn("| 승인 예산 상한 | 미정 |", approved_plan)
        self.assertIn("결빙", approved_plan)

    def test_import_does_not_displace_newer_live_briefing(self):
        recent = self.service.create_briefing(news=[], festivals=[{"name": "새 축제"}])
        self.service.db.execute("UPDATE briefings SET created_at = ? WHERE id = ?", ("2027-02-01", recent["id"]))
        self.runtime.ensure_verified_snapshot()
        self.assertEqual(self.service.latest_briefing()["id"], recent["id"])
        self.assertEqual(len(self.service.list_briefings()), 1)

    def test_newer_demo_cannot_suppress_the_verified_snapshot(self):
        request = dict(self.runtime.default_input["request"], data_mode="demo")
        demo = self.service.create_briefing(news=[], festivals=[{"name": "시연용"}], request=request)
        self.service.db.execute("UPDATE briefings SET created_at = ? WHERE id = ?", ("2027-02-01", demo["id"]))
        briefing = self.runtime.ensure_verified_snapshot()
        self.assertEqual(briefing["status"], "pending")
        self.assertIn("verified_at", briefing["payload"])

    def test_total_outage_is_not_approvable_or_allowed_to_suppress_verified_data(self):
        failed = self.service.create_briefing(news=[], source_errors={"festivals": {}, "news": {}})
        self.service.db.execute("UPDATE briefings SET created_at = ? WHERE id = ?", ("2027-02-01", failed["id"]))
        with self.assertRaisesRegex(ValueError, "수집"):
            self.service.approve_briefing(failed["id"], "테스트")
        self.assertEqual(self.service.list_plans(), [])
        self.assertIn("verified_at", self.runtime.ensure_verified_snapshot()["payload"])

    def test_restart_keeps_verified_data_current_after_demo_and_outage(self):
        verified = self.runtime.ensure_verified_snapshot()
        self.service.create_briefing(news=[], request=dict(self.runtime.default_input["request"], data_mode="demo"))
        self.service.create_briefing(news=[], source_errors={"news": {}, "festivals": {}})
        reopened = Runtime(self.runtime.database.path)
        self.addCleanup(reopened.database.close)
        self.assertEqual(reopened.ensure_verified_snapshot(), verified)
        self.assertEqual(reopened.controller.state()["briefings"][0], verified)
        self.assertEqual(len(reopened.controller.state()["briefings"]), 3)

    def test_restart_preserves_newer_live_data_when_snapshot_was_never_inserted(self):
        live = self.service.create_briefing(news=[], festivals=[{"name": "실제 축제"}])
        self.service.db.execute("UPDATE briefings SET created_at = ? WHERE id = ?", ("2027-02-01", live["id"]))
        for options in (
            {"request": dict(self.runtime.default_input["request"], data_mode="demo")},
            {"source_errors": {"news": {}, "festivals": {}}},
        ):
            with self.subTest(options=options):
                self.service.create_briefing(news=[], **options)
                reopened = Runtime(self.runtime.database.path)
                self.addCleanup(reopened.database.close)
                self.assertEqual(reopened.ensure_verified_snapshot()["id"], live["id"])
                rows = reopened.controller.state()["briefings"]
                self.assertEqual(rows[0]["id"], live["id"])
                self.assertTrue(all(not row["payload"].get("verified_at") for row in rows))

    @patch("foursight.app.FestivalCollector.collect_public_standard", side_effect=OSError("offline"))
    @patch("foursight.app.NewsCollector.collect", side_effect=OSError("offline"))
    def test_live_refresh_never_falls_back_to_demo(self, *_):
        payload = self.runtime.run_morning()["payload"]
        self.assertEqual(payload["festivals"], [])
        self.assertEqual(payload["analogs"], [])
        self.assertNotIn("budget", payload["request"])
        self.assertEqual(set(payload["source_errors"]), {"news", "festivals"})
