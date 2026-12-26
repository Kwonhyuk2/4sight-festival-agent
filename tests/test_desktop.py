import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt, QUrl
from PySide6.QtWidgets import QApplication, QLabel, QTextBrowser, QWidget

from foursight.app import Runtime
from foursight.desktop import APP_STYLE, FourSightDesktopWindow, ensure_demo_briefing
from foursight.desktop_calendar import FestivalCalendarWidget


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
                {
                    "title": "야간 축제 안전관리 강화",
                    "source": "지역신문",
                    "link": "https://example.test/1",
                    "related_festivals": ["서울빛초롱축제"],
                },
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

    def test_native_app_starts_with_orchestrator_and_separate_approval_workspace(self):
        self.assertEqual(self.window.objectName(), "foursight-desktop-app")
        self.assertEqual(self.window.navigation.count(), 5)
        self.assertEqual(self.window.workspace.count(), 5)
        self.assertEqual(self.window.workspace.currentIndex(), 0)
        self.assertEqual(self.window.workspace.widget(0).objectName(), "orchestrator-workspace")
        self.assertEqual(self.window.workspace.widget(1).objectName(), "approval-workspace")
        self.assertEqual(self.window.page_title.text(), "대화형 축제 오케스트레이터")
        self.assertEqual(
            [self.window.navigation.item(index).text() for index in range(5)],
            ["오케스트레이터", "검토·승인", "오늘의 개요", "축제 캘린더", "승인 기획서"],
        )
        self.assertTrue(all(not self.window.navigation.item(index).icon().isNull() for index in range(5)))
        self.assertFalse(self.window.refresh_button.icon().isNull())
        self.assertIsNotNone(self.window.findChild(QWidget, "briefing-context-band"))
        self.assertTrue(self.window.findChild(QWidget, "orchestrator-workspace").isAncestorOf(self.window.run_button))
        self.assertTrue(self.window.findChild(QWidget, "approval-workspace").isAncestorOf(self.window.approve_button))
        self.assertFalse(self.window.findChild(QWidget, "orchestrator-workspace").isAncestorOf(self.window.approve_button))
        self.assertIsNotNone(self.window.findChild(object, "orchestrator-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "approval-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "briefing-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "calendar-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "planning-workspace"))

    def test_native_app_uses_a_festival_editorial_tone_not_procurement_green(self):
        self.assertIn("#B44932", APP_STYLE)
        self.assertIn("#FBF6F1", APP_STYLE)
        self.assertNotIn("#167A56", APP_STYLE)

    def test_conversation_orchestrator_dominates_main_workspace(self):
        self.window.navigation.setCurrentRow(0)
        self.window.resize(1440, 900)
        self.window.show()
        self.app.processEvents()
        page = self.window.findChild(QWidget, "orchestrator-workspace")
        chat = self.window.findChild(QWidget, "orchestrator-chat-card")
        run_panel = self.window.findChild(QWidget, "run-briefing-panel")
        self.assertIsNotNone(chat)
        chat_position = chat.mapTo(page, QPoint(0, 0))
        run_position = run_panel.mapTo(page, QPoint(0, 0))
        self.assertLess(chat_position.y(), run_position.y())
        self.assertGreaterEqual(chat.width(), int(page.width() * 0.9))

    def test_sidebar_bottom_exposes_html_team_role_map(self):
        self.window.resize(1180, 720)
        self.window.show()
        self.app.processEvents()
        summary = self.window.findChild(QTextBrowser, "team-role-summary")
        version = self.window.findChild(QWidget, "sidebar-version")
        self.assertIsNotNone(summary)
        self.assertIsNotNone(version)
        text = summary.toPlainText()
        self.assertIn("고아름", text)
        self.assertIn("UI · 기능", text)
        self.assertIn("권혁", text)
        self.assertIn("전체 설계 · 개발", text)
        self.assertIn("황길종", text)
        self.assertIn("테스트 · 검증 · 템플릿 개발", text)
        self.assertIn("전체 역할도 보기", text)
        self.assertIn("PDF 다운로드", text)
        self.assertLess(self.window.navigation.geometry().bottom(), summary.geometry().top())
        last_item_rect = self.window.navigation.visualItemRect(self.window.navigation.item(4))
        self.assertLess(last_item_rect.bottom(), self.window.navigation.viewport().height())
        self.assertLess(summary.geometry().bottom(), version.geometry().top())
        self.assertTrue(self.window.team_role_map_path.exists())
        self.assertTrue(self.window.team_role_map_pdf_path.exists())

        with patch("foursight.desktop.QDesktopServices.openUrl") as open_url:
            self.window._open_team_role_map(QUrl("team-role://pdf"))
            open_url.assert_called_once()
            opened = open_url.call_args.args[0].toLocalFile()
            self.assertEqual(Path(opened), self.window.team_role_map_pdf_path)

    def test_calendar_selection_shows_only_related_clickable_articles(self):
        self.window.refresh_state()
        self.window.calendar_news.extend(
            [
                {"title": "도심 야간 교통 단속 확대", "source": "교통신문", "link": "https://example.test/3"},
                {"title": "청계천 수질 정비 공사", "source": "환경신문", "link": "https://example.test/4"},
            ]
        )
        festival = self.briefing["payload"]["festivals"][0]
        self.window.calendar_widget.select_festival(festival)
        self.app.processEvents()
        related_text = self.window.calendar_related_articles.toPlainText()
        related_html = self.window.calendar_related_articles.toHtml()
        self.assertIn("야간 축제 안전관리 강화", related_text)
        self.assertNotIn("가족 체험 행사 확대", related_text)
        self.assertNotIn("도심 야간 교통 단속 확대", related_text)
        self.assertNotIn("청계천 수질 정비 공사", related_text)
        self.assertIn("https://example.test/1", related_html)
        self.assertTrue(self.window.calendar_related_articles.openExternalLinks())

    def test_created_plan_opens_the_approved_plan_workspace(self):
        self.runtime.service.approve_briefing(self.briefing["id"], "테스트 승인자")
        self.window.refresh_state()
        self.window.create_plan()
        self.app.processEvents()
        self.assertEqual(self.window.navigation.currentRow(), 4)
        self.assertEqual(self.window.workspace.currentWidget().objectName(), "planning-workspace")

    def test_new_desktop_install_starts_with_one_offline_demo_briefing(self):
        empty_runtime = Runtime(Path(self.tempdir.name) / "fresh-desktop.db")
        try:
            first = ensure_demo_briefing(empty_runtime)
            second = ensure_demo_briefing(empty_runtime)
            state = empty_runtime.controller.state()
            self.assertEqual(first["id"], second["id"])
            self.assertEqual(len(state["briefings"]), 1)
            self.assertEqual(len(first["payload"]["festivals"]), 3)
            self.assertEqual(first["payload"]["data_mode"], "demo")
            self.assertIn("시연", first["title"])
            self.assertIn("시연", first["summary"])
            demo_window = FourSightDesktopWindow(empty_runtime)
            self.app.processEvents()
            try:
                self.assertTrue(demo_window.data_mode_badge.isVisibleTo(demo_window))
                self.assertIn("시연용", demo_window.data_mode_badge.text())
            finally:
                demo_window.close()
            approved = empty_runtime.service.approve_briefing(first["id"], "테스트 승인자")
            plan = empty_runtime.service.create_plan(approved["id"])
            self.assertIn("시연용 데이터", plan["content"])
        finally:
            empty_runtime.database.close()

    def test_calendar_groups_festivals_by_month_and_selection_shows_truthful_details(self):
        rows = [
            {
                "name": "봄 문화축제",
                "start_date": "2026-05-02",
                "end_date": "2026-05-04",
                "address": "서울광장",
                "venue": "야외무대",
                "organizer": "서울시",
                "scale": "프로그램 12개",
                "description": "가족 체험과 공연",
            },
            {
                "name": "규모 미상 축제",
                "start_date": "2026-05-20",
                "end_date": "2026-05-20",
                "address": "한강공원",
            },
            {
                "name": "역전 일정 축제",
                "start_date": "2026-05-25",
                "end_date": "2026-05-10",
                "address": "서울광장",
            },
        ]
        replaced_cells = list(self.window.calendar_widget.day_cells)
        self.window.calendar_widget.set_festivals(rows)
        self.app.processEvents()
        self.assertFalse(any(cell.isVisible() for cell in replaced_cells))
        self.assertIsInstance(self.window.calendar_widget, FestivalCalendarWidget)
        self.assertEqual(self.window.calendar_widget.month_label.text(), "2026년 5월")
        self.assertEqual(len(self.window.calendar_widget.visible_festivals), 2)
        self.assertEqual(len(self.window.calendar_widget.unscheduled_festivals), 1)
        self.window.calendar_widget.resize(760, 650)
        self.window.calendar_widget.show()
        self.app.processEvents()
        self.assertLess(
            self.window.calendar_widget.controls_bar.geometry().bottom(),
            self.window.calendar_widget.day_cells[0].geometry().top(),
        )

        self.window.calendar_widget.select_festival(rows[1])
        self.app.processEvents()
        self.assertEqual(self.window.calendar_detail_title.text(), "규모 미상 축제")
        self.assertIn("한강공원", self.window.calendar_detail_location.text())
        self.assertIn("정보 없음", self.window.calendar_detail_scale.text())
        self.window.calendar_widget.select_festival(rows[2])
        self.app.processEvents()
        self.assertEqual(self.window.calendar_detail_title.text(), "역전 일정 축제")
        self.assertIn("정보 없음", self.window.calendar_detail_period.text())
        self.window._clear_state()
        self.assertEqual(self.window.calendar_detail_title.text(), "축제를 선택해 주세요")
        self.assertIn("정보 없음", self.window.calendar_detail_location.text())

    def test_calendar_replaces_pre_show_cells_without_overlay(self):
        calendar = FestivalCalendarWidget()
        old_cells = list(calendar.day_cells)
        calendar.set_festivals(
            [{"name": "오월 축제", "start_date": "2026-05-01", "end_date": "2026-05-02"}]
        )
        calendar.resize(760, 650)
        calendar.show()
        self.app.processEvents()
        try:
            self.assertFalse(any(cell.isVisible() for cell in old_cells))
        finally:
            calendar.close()

    def test_briefing_state_populates_kpis_range_visual_and_evidence_quality(self):
        self.window.refresh_state()
        self.app.processEvents()
        self.assertEqual(self.window.kpi_news.value_label.text(), "2")
        self.assertEqual(self.window.kpi_festivals.value_label.text(), "3")
        self.assertIn("54–74", self.window.kpi_demand.value_label.text())
        self.assertEqual(self.window.news_table.rowCount(), 2)
        self.assertEqual(self.window.festival_table.rowCount(), 3)
        self.assertIsNotNone(self.window.findChild(QWidget, "demand-range-plot"))
        self.assertIsNotNone(self.window.findChild(QWidget, "evidence-quality"))
        self.assertEqual(self.window.demand_visual.values, (54, 64, 74, 80))
        self.assertEqual(self.window.demand_visual.actual_values, (55, 72, 64))
        self.assertLessEqual(self.window.demand_visual.maximumHeight(), 240)
        self.assertEqual(self.window.evidence_visual.counts, (2, 3, 3))
        self.assertIn("정원", self.window.demand_decision_label.text())
        self.assertIn("회", self.window.operation_scale_value.text())
        self.assertEqual(self.window.kpi_demand.property("priority"), "primary")
        self.assertTrue(
            all(
                not card.icon_label.pixmap().isNull()
                for card in (
                    self.window.kpi_news,
                    self.window.kpi_festivals,
                    self.window.kpi_demand,
                    self.window.kpi_capacity,
                )
            )
        )

    def test_approved_plan_workspace_lists_and_switches_standard_documents(self):
        self.runtime.service.approve_briefing(self.briefing["id"], "첫 승인자")
        first = self.runtime.service.create_plan(self.briefing["id"])
        data = self.runtime.default_input
        second_briefing = self.runtime.service.create_briefing(
            news=[], festivals=[], request={**data["request"], "region": "두 번째 지역"}, analogs=data["analogs"]
        )
        self.runtime.service.approve_briefing(second_briefing["id"], "둘째 승인자")
        second = self.runtime.service.create_plan(second_briefing["id"])

        self.window.refresh_state()
        self.app.processEvents()
        self.assertEqual(self.window.plan_list.count(), 2)
        self.assertEqual(self.window.plan_list.item(0).data(Qt.UserRole), second["id"])
        self.window.plan_list.setCurrentRow(1)
        self.app.processEvents()
        self.assertIn("첫 승인자", self.window.plan_text.toPlainText())
        self.assertIn("4Sight 표준 축제기획서 v1.0", self.window.plan_text.toPlainText())
        rendered = self.window.plan_text.toHtml()
        source_html = self.window._render_plan_report_html(first)
        self.assertGreaterEqual(rendered.count("<img"), 3)
        for source in (
            "https://commons.wikimedia.org/wiki/File:Andong_Mask_Dance_Festival_2006-01.jpg",
            "https://commons.wikimedia.org/wiki/File:Jinju_namgang_lantern_festival_castle_Beacon_lantern.jpg",
            "https://commons.wikimedia.org/wiki/File:Seoul_Lantern_Festival_2014.jpg",
        ):
            self.assertIn(source, source_html)
        self.assertNotIn('width="500" height="208"', source_html)
        self.assertNotIn('width="148" height="96"', source_html)
        self.assertIn("ACTUAL FESTIVAL BENCHMARKS", self.window.plan_text.toPlainText())
        self.assertIn("실제 축제 현장 사진", self.window.plan_text.toPlainText())
        self.assertIn("현재 기획 대상 행사의 사진은 아닙니다", self.window.plan_text.toPlainText())
        self.assertIn("4Sight 담당 범위", self.window.plan_text.toPlainText())
        self.window.resize(1180, 720)
        self.app.processEvents()
        self.assertEqual(self.window.plan_text.horizontalScrollBar().maximum(), 0)

    def test_pipeline_represents_actual_briefing_state(self):
        self.window.refresh_state()
        self.assertEqual(len(self.window.pipeline_stages), 5)
        self.assertEqual(
            [stage.property("state") for stage in self.window.pipeline_stages],
            ["complete", "complete", "complete", "complete", "current"],
        )
        self.assertTrue(all(not icon.pixmap().isNull() for icon in self.window.pipeline_icons))

    def test_evidence_flow_counts_only_usable_program_attendance_records(self):
        data = self.runtime.default_input
        self.runtime.service.create_briefing(
            news=[],
            festivals=[],
            request=data["request"],
            analogs=[{"festival_visitors": 12000, "source": "축제 결과보고서"}],
        )
        self.window.refresh_state()
        self.assertEqual(self.window.evidence_visual.counts, (0, 0, 0))
        self.assertEqual(self.window.kpi_demand.value_label.text(), "보류")

    def test_range_visual_renders_offscreen_without_native_crash(self):
        root = Path(__file__).resolve().parents[1]
        probe = """
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PySide6.QtWidgets import QApplication
from foursight.desktop import DemandRangePlot
app = QApplication([])
widget = DemandRangePlot()
widget.resize(700, 260)
widget.set_values(54, 64, 74, 80)
widget.show()
app.processEvents()
image = widget.grab()
raise SystemExit(0 if not image.isNull() else 2)
"""
        result = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=root,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_range_visual_keeps_outlying_actual_records_visible(self):
        self.window.demand_visual.set_values(54, 64, 74, 80, actual_values=[55, 72, 500])
        visible_max = self.window.demand_visual.viewRange()[0][1]
        self.assertGreaterEqual(visible_max, 500)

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

    def test_briefing_answer_renders_four_persona_cards_in_two_by_two_grid(self):
        self.window.resize(1180, 720)
        self.window.show()
        self.app.processEvents()
        self.window.chat_input.setText("오늘 아침 브리핑 보여줘")
        self.window.submit_chat()
        self.app.processEvents()

        grid = self.window.findChild(QWidget, "persona-analysis-grid")
        self.assertIsNotNone(grid)
        cards = [
            self.window.findChild(QWidget, f"persona-{persona_id}")
            for persona_id in ("achiever", "optimizer", "creator", "guardian")
        ]
        self.assertFalse(any(card is None for card in cards))
        cards = [card for card in cards if card is not None]
        self.assertLess(cards[0].geometry().x(), cards[1].geometry().x())
        self.assertLess(cards[0].geometry().y(), cards[2].geometry().y())
        combined = " ".join(label.text() for card in cards for label in card.findChildren(QLabel))
        for label in ("성과 추구형", "실속 중심형", "경험 창출형", "안정 운영형"):
            self.assertIn(label, combined)


if __name__ == "__main__":
    unittest.main()
