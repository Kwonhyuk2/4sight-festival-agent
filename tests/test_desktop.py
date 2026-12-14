import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from foursight.app import Runtime
from foursight.desktop import FourSightDesktopWindow


class DesktopAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.runtime = Runtime(Path(self.tempdir.name) / "desktop.db")
        data = self.runtime.default_input
        self.briefing = self.runtime.service.create_briefing(
            news=[
                {"title": "야간 축제 안전관리 강화", "source": "지역신문", "link": "https://example.test/1"},
                {"title": "가족 체험 행사 확대", "source": "문화일보", "link": "https://example.test/2"},
            ],
            festivals=data["festivals"][:3],
            request=data["request"],
            analogs=data["analogs"],
        )
        self.window = FourSightDesktopWindow(self.runtime)
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.runtime.database.close()
        self.tempdir.cleanup()

    def test_native_app_has_three_visual_workspaces(self):
        self.assertEqual(self.window.objectName(), "foursight-desktop-app")
        self.assertEqual(self.window.navigation.count(), 3)
        self.assertEqual(self.window.workspace.count(), 3)
        self.assertEqual(self.window.workspace.currentIndex(), 0)
        self.assertIsNotNone(self.window.findChild(object, "orchestrator-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "briefing-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "planning-workspace"))

    def test_briefing_state_populates_kpis_charts_and_evidence_tables(self):
        self.window.refresh_state()
        self.app.processEvents()
        self.assertEqual(self.window.kpi_news.value_label.text(), "2")
        self.assertEqual(self.window.kpi_festivals.value_label.text(), "3")
        self.assertIn("54–74", self.window.kpi_demand.value_label.text())
        self.assertEqual(self.window.news_table.rowCount(), 2)
        self.assertEqual(self.window.festival_table.rowCount(), 3)
        self.assertGreater(self.window.demand_series.count(), 0)
        self.assertGreater(self.window.evidence_series.count(), 0)

    def test_conversation_drives_orchestrator_and_approval_gate(self):
        self.window.chat_input.setText("오늘 아침 브리핑 보여줘")
        self.window.submit_chat()
        self.app.processEvents()
        self.assertIn("프로그램 참여 범위", self.window.last_agent_message.text())
        self.assertTrue(self.window.approve_button.isEnabled())
        self.assertFalse(self.window.create_plan_button.isEnabled())

        self.window.chat_input.setText(f"브리핑 {self.briefing['id']} 승인")
        self.window.submit_chat()
        self.app.processEvents()
        self.assertTrue(self.window.create_plan_button.isEnabled())
        self.assertIn("승인", self.window.approval_status.text())


if __name__ == "__main__":
    unittest.main()
