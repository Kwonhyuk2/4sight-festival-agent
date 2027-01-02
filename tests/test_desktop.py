import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate, QPoint, Qt, QUrl
from PySide6.QtGui import QColor, QImage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QCalendarWidget, QComboBox, QLabel, QTextBrowser, QWidget

from foursight.app import Runtime
from foursight.desktop import APP_STYLE, FourSightDesktopWindow, ensure_demo_briefing
from foursight.desktop_calendar import FestivalCalendarWidget
from foursight.desktop_theme import ACCENT, CANVAS, NAVY, SURFACE
from foursight.report_assets import CALENDAR_EDITION_IMAGES, report_asset_path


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

    def test_verified_clips_and_schedule_share_the_pending_briefing(self):
        self.runtime.database.execute("UPDATE briefings SET created_at = ?", ("2026-12-31",))
        briefing = self.runtime.ensure_verified_snapshot()
        self.window.refresh_state()
        self.window.navigation.setCurrentIndex(1)
        self.app.processEvents()
        self.window.calendar_widget.set_period(date(2027, 1, 1), date(2027, 1, 31))
        calendar = self.window.calendar_widget
        self.assertEqual(len(calendar.result_rows), 3)
        self.assertEqual(calendar.overlap_days, 24)
        event = next(row for row in calendar.result_rows if row["festival_id"] == "pyeongchang-trout-2027")
        calendar.select_festival(event)
        details = self.window.calendar_related_articles.toHtml()
        self.assertIn("idxno=71301", details)
        self.assertIn("bo_no=72", details)
        self.assertNotIn("idxno=71065", details)
        self.assertIn("2027-02-09", self.window.calendar_detail_period.text())
        self.assertIn("공식 일정·뉴스 검증 브리핑", self.window.snapshot_title.text())
        self.assertEqual(self.window.approval_festival_table.rowCount(), 3)
        self.assertEqual(self.window.approval_news_table.rowCount(), 3)
        self.assertFalse(self.window.create_plan_button.isEnabled())
        self.assertEqual(self.runtime.service.get_briefing(briefing["id"])["status"], "pending")

    def test_duplicate_names_still_link_news_by_edition_id_in_both_scopes(self):
        rows = [{"name": "동명 겨울축제", "id": "shared", "festival_id": key, "start_date": "2027-01-08", "end_date": "2027-01-09"}
                for key in ("east", "west")]
        news = [{"title": "동명 겨울축제 동부 기사", "link": "https://example.test/east", "related_festival_ids": ["east"]},
                {"title": "동명 겨울축제 서부 기사", "link": "https://example.test/west", "related_festival_ids": ["west"]},
                {"title": "동명 겨울축제 회차 미상", "link": "https://example.test/unknown"}]
        self.runtime.service.create_briefing(news=news, festivals=rows)
        self.window.refresh_state()
        for scope in range(2):
            if scope:
                self.runtime.service.create_briefing(news=[])
                self.window.refresh_state()
                self.window.calendar_widget.scope_choice.setCurrentIndex(1)
            self.assertEqual(self.window._related_news_for_festival(rows[0]), news[:1])
            self.assertEqual(self.window._related_news_for_festival(rows[1]), news[1:2])

    def test_next_month_keeps_selected_multi_month_range(self):
        widget = self.window.calendar_widget
        widget.set_festivals([{"name": "겨울축제", "start_date": "2027-01-25", "end_date": "2027-02-09"}])
        period = date(2027, 1, 25), date(2027, 2, 2)
        widget.set_period(*period)
        widget.change_month(1)
        self.assertEqual(widget.current_month, date(2027, 2, 1))
        self.assertEqual(widget.active_period, period)

    def test_native_app_starts_with_orchestrator_and_separate_approval_workspace(self):
        self.assertEqual(self.window.objectName(), "foursight-desktop-app")
        self.assertEqual(self.window.navigation.count(), 6)
        self.assertEqual(self.window.workspace.count(), 6)
        self.assertEqual(self.window.workspace.currentIndex(), 0)
        self.assertEqual(self.window.workspace.widget(0).objectName(), "orchestrator-workspace")
        self.assertEqual(self.window.workspace.widget(1).objectName(), "approval-workspace")
        self.assertEqual(self.window.page_title.text(), "대화형 축제 오케스트레이터")
        self.assertEqual(
            [self.window.navigation.tabText(index).replace("&&", "&") for index in range(6)],
            ["오케스트레이터", "축제 탐색·승인", "승인 기획서", "기준정보 설정", "팀 R&R", "캡스톤 WBS"],
        )
        self.assertTrue(all(not self.window.navigation.tabIcon(index).isNull() for index in range(6)))
        self.assertFalse(self.window.refresh_button.icon().isNull())
        self.assertTrue(self.window.findChild(QWidget, "orchestrator-workspace").isAncestorOf(self.window.run_button))
        self.assertTrue(self.window.findChild(QWidget, "approval-workspace").isAncestorOf(self.window.approve_button))
        self.assertFalse(self.window.findChild(QWidget, "orchestrator-workspace").isAncestorOf(self.window.approve_button))
        self.assertIsNotNone(self.window.findChild(object, "orchestrator-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "approval-workspace"))
        self.assertIsNone(self.window.findChild(object, "briefing-workspace"))
        combined = self.window.workspace.widget(1)
        assert combined is not None
        self.assertTrue(combined.isAncestorOf(self.window.calendar_widget))
        self.assertIsNotNone(self.window.findChild(object, "planning-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "persona-settings-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "team-roles-workspace"))
        self.assertIsNotNone(self.window.findChild(object, "presentation-wbs-workspace"))

    def test_presentation_wbs_keeps_all_three_people_parallel_until_january_30(self):
        self.window.navigation.setCurrentIndex(5)
        self.app.processEvents()
        self.assertEqual(self.window.page_title.text(), "1월 30일 최종 발표 WBS")
        self.assertEqual(self.window.workspace.currentWidget().objectName(), "presentation-wbs-workspace")
        self.assertEqual(self.window.wbs_table.rowCount(), 51)
        self.assertEqual(self.window.wbs_table.columnCount(), 8)
        self.assertEqual(
            [self.window.wbs_table.horizontalHeaderItem(column).text() for column in range(8)],
            ["업무 · 소요기간", "담당자", "12/29–1/3", "1/4–1/10", "1/11–1/17", "1/18–1/24", "1/25–1/29", "1/30"],
        )
        owner_weeks = {"고아름": set(), "권혁": set(), "황길종": set()}
        owner_rows = {"고아름": 0, "권혁": 0, "황길종": 0}
        tasks = []
        for row in range(self.window.wbs_table.rowCount()):
            task = self.window.wbs_table.item(row, 0).text()
            owner = self.window.wbs_table.item(row, 1).text()
            tasks.append(task)
            owner_rows[owner] += 1
            self.assertRegex(task.splitlines()[-1], r"(주|일)")
            for week_column in range(2, 8):
                if self.window.wbs_table.item(row, week_column).text():
                    owner_weeks[owner].add(week_column)
        self.assertEqual(owner_rows, {"고아름": 17, "권혁": 17, "황길종": 17})
        self.assertTrue(all(weeks == set(range(2, 8)) for weeks in owner_weeks.values()))
        task_text = "\n".join(tasks)
        for required in (
            "대상 사용자·핵심 이용 흐름 정의",
            "화면 목적·데이터 필드·상태 전이 정의",
            "정보 위계·좌측 메뉴·화면 이동 설계",
            "오케스트레이터 대화 UI·입력 폼 구현",
            "검토·승인 복수선택 UI 구현",
            "캘린더·기사·공문·공지 연결 UI",
            "오류·빈 값·최소 화면 상태 구현",
            "접근성·해상도·가독성 점검",
            "제품 목표·범위·개발 우선순위 확정",
            "아키텍처·모듈·서비스 경계 설계",
            "데이터 모델·데이터베이스 설계",
            "뉴스·축제 데이터·API 어댑터",
            "오케스트레이터 파이프라인 개발",
            "전문 에이전트 파이프라인 개발",
            "승인 게이트·승인 전 생성 차단",
            "기획서 생성·조회·결과 재현 로직",
            "보안·API·데이터 정합성 처리",
            "테스트 결함 백엔드 수정·회귀 지원",
            "기획서 템플릿·승인 이력·출처 데이터 연동",
            "완료 조건·근거·누락값 검증 기준 수립",
            "단위 테스트 케이스·테스트 데이터 구축",
            "통합 테스트·서비스 계층 추적 검증",
            "사용자 시나리오·회귀 테스트 설계",
            "정상·오류·빈 값·최소 화면 검증",
            "승인 차단·승인 후 결과 재현 검증",
            "근거 링크·기사 연결·데이터 정합성 검증",
            "결함 재현 절차·기대 결과·증거 화면 기록",
            "축제 기획서 템플릿 개발",
            "검토 기록·검증 보고서 템플릿 개발",
            "Windows 실행파일 검증",
            "macOS 실행파일 검증",
            "Linux 실행파일 검증",
            "릴리스 공동 승인·최종 제출물 품질 확인",
        ):
            self.assertIn(required, task_text)
        self.assertIn("병렬", self.window.wbs_parallel_rule.text())

    def test_native_app_uses_reference_navy_and_white_palette(self):
        self.assertIn("QFrame#top-navigation { background: #101C36", APP_STYLE)
        self.assertIn("#F4F6F9", APP_STYLE)
        self.assertIn("#35435C", APP_STYLE)
        self.assertIn("QFrame.card { background: #FFFFFF", APP_STYLE)
        self.assertNotIn("#B44932", APP_STYLE)
        self.assertNotIn("#B44932", self.window.event_condition_inputs["event_purpose"].styleSheet())

    def test_single_horizontal_header_stays_in_place_across_all_pages(self):
        self.window.resize(1180, 720)
        self.window.show()
        self.app.processEvents()
        header = self.window.findChild(QWidget, "top-navigation")
        self.assertIsNotNone(header)
        assert header is not None
        self.assertIsNone(self.window.findChild(QWidget, "sidebar"))
        logo = header.findChild(QLabel, "festiq-logo")
        assert logo is not None
        self.assertEqual(logo.accessibleName(), "FestiQ — Four perspectives, one decision")
        self.assertFalse(logo.pixmap().isNull())
        self.assertTrue(logo.pixmap().hasAlphaChannel())
        nav = self.window.navigation
        self.assertLess(logo.geometry().right(), nav.x())
        original = header.geometry()
        for index in (1, 2, 3, 4, 5, 0):
            nav.setCurrentIndex(index)
            self.app.processEvents()
            self.assertEqual(self.window.workspace.currentIndex(), index)
            self.assertTrue(header.isVisible())
            self.assertEqual(header.geometry(), original)
            self.assertLess(nav.tabRect(index).right(), nav.width())

    def test_conversation_orchestrator_dominates_main_workspace(self):
        self.window.navigation.setCurrentIndex(0)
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

    def test_event_purpose_and_new_briefing_controls_match_neighboring_proportions(self):
        self.window.navigation.setCurrentIndex(0)
        self.window.resize(1440, 900)
        self.window.show()
        self.app.processEvents()

        purpose = self.window.event_condition_inputs["event_purpose"]
        participant_min = self.window.event_condition_inputs["participant_min"]
        run_panel = self.window.findChild(QWidget, "run-briefing-panel")
        workflow = self.window.findChild(QWidget, "agent-workflow")

        self.assertIsNotNone(run_panel)
        self.assertIsNotNone(workflow)
        self.assertLessEqual(purpose.width(), participant_min.parentWidget().width())
        self.assertLessEqual(run_panel.width(), int(workflow.width() * 0.45))

        self.window._morning_failed("테스트 오류")
        self.assertEqual(self.window.run_button.text(), "검색·분석")

    def test_optional_event_conditions_are_available_before_the_first_agent_run(self):
        self.assertEqual(
            set(self.window.event_condition_inputs),
            {
                "event_purpose",
                "participant_min",
                "participant_max",
                "budget_min",
                "budget_max",
                "event_start",
                "event_end",
            },
        )
        self.assertEqual(self.window._collect_event_conditions(), {})

        for key, text in (
            ("event_purpose", "지역 상권 활성화"), ("participant_min", "200명"),
            ("participant_max", "300명"), ("budget_min", "800만원"), ("budget_max", "1200만원"),
        ):
            editor = self.window.event_condition_inputs[key]
            self.assertIsInstance(editor, QComboBox)
            index = editor.findText(text)
            self.assertGreater(index, 0)
            editor.setCurrentIndex(index)
        for key, day in (("event_start", 1), ("event_end", 3)):
            editor = self.window.event_condition_inputs[key]
            calendar = editor.findChild(QCalendarWidget)
            self.assertIsNotNone(calendar)
            calendar.clicked.emit(QDate(2027, 5, day))

        self.assertEqual(
            self.window._collect_event_conditions(),
            {
                "event_purpose": "지역 상권 활성화",
                "participant_min": 200,
                "participant_max": 300,
                "budget_min": 8_000_000,
                "budget_max": 12_000_000,
                "event_start": "2027-05-01",
                "event_end": "2027-05-03",
            },
        )
        conditions = self.window.findChild(QWidget, "event-condition-card")
        self.assertTrue(self.window.findChild(QWidget, "orchestrator-workspace").isAncestorOf(conditions))
        self.window.event_condition_inputs["budget_min"].setEditText("8,500,000원")
        self.assertEqual(self.window._collect_event_conditions()["budget_min"], 8_500_000)
        conditions.findChild(QWidget, "event-condition-reset").click()
        self.assertEqual(self.window._collect_event_conditions(), {})

    def test_event_condition_manual_values_are_preserved(self):
        inputs = self.window.event_condition_inputs
        self.assertTrue(inputs["event_purpose"].isEditable())
        inputs["event_purpose"].setEditText("전통시장 야간 문화행사")
        inputs["budget_min"].setEditText("850만원")
        inputs["participant_min"].setEditText("-150")
        self.assertEqual(self.window._collect_event_conditions(), {
            "event_purpose": "전통시장 야간 문화행사", "budget_min": 8_500_000,
        })

    def test_budget_input_preserves_won_prefix_and_space_grouping(self):
        inputs = self.window.event_condition_inputs
        for formatted in ("₩8,500,000", "8 500 000", "8\u00a0500\u00a0000원"):
            with self.subTest(formatted=formatted):
                inputs["budget_min"].setEditText(formatted)
                inputs["budget_max"].setEditText("₩12,000,000")
                self.assertEqual(self.window._collect_event_conditions(), {
                    "budget_min": 8_500_000, "budget_max": 12_000_000,
                })

    def test_team_roles_have_a_dedicated_sidebar_icon_and_download_workspace(self):
        self.window.resize(1180, 720)
        self.window.show()
        with patch("foursight.desktop.QDesktopServices.openUrl") as open_url:
            self.window.navigation.setCurrentIndex(4)
            self.app.processEvents()
            open_url.assert_not_called()
        self.assertIsNone(self.window.findChild(QTextBrowser, "team-role-summary"))
        workspace = self.window.findChild(QWidget, "team-roles-workspace")
        self.assertEqual(self.window.workspace.currentWidget(), workspace)
        role_map = self.window.findChild(QWebEngineView, "team-role-map-view")
        self.assertIsNotNone(role_map)
        assert role_map is not None
        self.assertEqual(Path(role_map.url().toLocalFile()), self.window.team_role_map_path)
        self.assertIsNone(self.window.findChild(QWidget, "team-role-open-button"))
        self.assertIsNotNone(self.window.findChild(QWidget, "team-role-pdf-button"))
        last_item_rect = self.window.navigation.tabRect(5)
        self.assertLess(last_item_rect.right(), self.window.navigation.width())
        self.assertTrue(self.window.team_role_map_path.exists())
        self.assertTrue(self.window.team_role_map_pdf_path.exists())

        with patch("foursight.desktop.QDesktopServices.openUrl") as open_url:
            self.window._open_team_role_map(QUrl("team-role://pdf"))
            open_url.assert_called_once()
            opened = open_url.call_args.args[0].toLocalFile()
            self.assertEqual(Path(opened), self.window.team_role_map_pdf_path)

    def test_bundled_role_map_palette_matches_desktop_theme(self):
        html = self.window.team_role_map_path.read_text(encoding="utf-8").lower()
        for name, color in (("paper", CANVAS), ("surface", SURFACE), ("accent", ACCENT), ("accent-deep", NAVY)):
            self.assertIn(f"--{name}: {color.lower()};", html)

    def test_approval_workspace_is_a_review_dashboard_not_a_single_chart(self):
        self.window.navigation.setCurrentIndex(1)
        self.window.festival_tabs.setCurrentIndex(1)
        self.window.resize(1440, 900)
        self.window.show()
        self.window.refresh_state()
        self.app.processEvents()

        self.assertIsNotNone(self.window.findChild(QWidget, "approval-dashboard-scroll"))
        self.assertEqual(self.window.approval_kpi_news.value_label.text(), "2")
        self.assertEqual(self.window.approval_kpi_festivals.value_label.text(), "3")
        self.assertEqual(self.window.approval_kpi_actuals.value_label.text(), "3")
        self.assertEqual(self.window.approval_demand_visual.values, (54, 64, 74, 80))
        self.assertEqual(self.window.approval_evidence_visual.counts, (2, 3, 3))
        self.assertEqual(self.window.approval_news_table.rowCount(), 2)
        self.assertEqual(self.window.approval_festival_table.rowCount(), 3)
        self.assertGreater(self.window.approval_news_table.height(), 100)

    def test_actual_participation_card_matches_neighboring_evidence_cards(self):
        actuals = self.window.approval_kpi_actuals
        news = self.window.approval_kpi_news
        self.assertEqual(actuals.styleSheet(), news.styleSheet())

    def test_approval_workspace_allows_multiple_candidates_and_opens_related_sources(self):
        self.window.navigation.setCurrentIndex(1)
        self.window.refresh_state()
        self.app.processEvents()

        self.assertEqual(len(self.window.recommendation_cards), 4)
        combined = " ".join(
            [button.text() for button in self.window.recommendation_radios]
            + [
                label.text()
                for card in self.window.recommendation_cards
                for label in card.findChildren(QLabel)
            ]
        )
        for rank in ("1추천", "2추천", "3추천", "4추천"):
            self.assertIn(rank, combined)
        self.assertFalse(self.window.approve_button.isEnabled())
        self.assertEqual(self.window.other_results_table.rowCount(), 0)

        self.window.recommendation_radios[0].click()
        self.window.recommendation_radios[1].click()
        self.app.processEvents()
        selected_names = [
            self.window.current_recommendations[index]["festival"]["name"]
            for index in (0, 1)
        ]
        refreshed = self.runtime.service.get_briefing(self.briefing["id"])
        self.assertEqual(refreshed["payload"]["selected_festival_names"], selected_names)
        self.assertTrue(self.window.approve_button.isEnabled())
        for selected_name in selected_names:
            self.assertIn(selected_name, self.window.selected_festival_report.toPlainText())

        news_index = next(
            index
            for index, item in enumerate(self.window.current_recommendations)
            if item["festival"]["name"] == "서울빛초롱축제"
        )
        if not self.window.recommendation_radios[news_index].isChecked():
            self.window.recommendation_radios[news_index].click()
        self.app.processEvents()
        report_html = self.window.selected_festival_report.toHtml()
        self.assertIn("https://example.test/1", report_html)
        self.assertIn("https://korean.visitkorea.or.kr/", report_html)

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
        self.runtime.service.select_briefing_festival(
            self.briefing["id"], self.briefing["payload"]["festivals"][0]["name"]
        )
        self.runtime.service.approve_briefing(self.briefing["id"], "테스트 승인자")
        self.window.refresh_state()
        self.window.create_plan()
        self.app.processEvents()
        self.assertEqual(self.window.navigation.currentIndex(), 2)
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
            empty_runtime.service.select_briefing_festival(
                first["id"], first["payload"]["festivals"][0]["name"]
            )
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
            self.window.calendar_widget.day_cells[0].mapTo(self.window.calendar_widget, QPoint()).y(),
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

    def test_calendar_filters_and_overlap_in_list_view(self):
        calendar = self.window.calendar_widget
        calendar.set_festivals([
            {"name": "봄 축제", "start_date": "2026-04-30", "end_date": "2026-05-03", "address": "서울"},
            {"name": "봄 음악회", "start_date": "2026-05-03", "end_date": "2026-05-04", "address": "서울"},
            {"name": "여름 축제", "start_date": "2026-06-01", "address": "부산"},
        ])
        calendar.year_choice.setCurrentIndex(calendar.year_choice.findData(2026))
        calendar.month_choice.setCurrentIndex(calendar.month_choice.findData(5))
        self.assertEqual(calendar.current_month, date(2026, 5, 1))
        calendar.set_period(date(2026, 5, 2), date(2026, 5, 4))
        self.assertEqual([r["name"] for r in calendar.result_rows], ["봄 축제", "봄 음악회"])
        self.assertEqual(calendar.overlap_days, 1)
        calendar.list_button.click()
        self.assertEqual(calendar.results_list.count(), 2)
        calendar.query.setText("음악회")
        self.assertEqual(calendar.results_list.count(), 1)
        self.assertEqual(calendar.overlap_days, 0)
        calendar.change_month(1)
        self.assertIsNone(calendar.selected_period)
        calendar.go_to_today()
        self.assertEqual(calendar.current_month, date.today().replace(day=1))

    def test_search_completion_opens_combined_results_without_approving(self):
        self.window._morning_completed({"summary": "완료"})
        self.assertEqual(self.window.navigation.currentIndex(), 1)
        self.assertEqual(self.window.festival_tabs.currentIndex(), 0)
        self.assertFalse(self.window.create_plan_button.isEnabled())
        latest = self.runtime.service.latest_briefing()
        assert latest is not None
        self.assertEqual(latest["status"], "pending")

    def test_calendar_candidate_is_explicit_and_archive_is_read_only(self):
        row = self.window.calendar_widget.result_rows[0]
        self.window.calendar_widget.select_festival(row)
        self.assertTrue(self.window.calendar_add_candidate.isEnabled())
        self.window.calendar_add_candidate.click()
        self.assertEqual(self.window.festival_tabs.currentIndex(), 1)
        latest = self.runtime.service.latest_briefing()
        assert latest is not None
        self.assertEqual(latest["payload"]["selected_festival_names"], [row["name"]])
        self.assertEqual(latest["status"], "pending")
        self.assertFalse(self.window.create_plan_button.isEnabled())

        previous = self.briefing["payload"]["festivals"][0]
        new = dict(previous, start_date="2030-03-02", end_date="2030-03-04")
        self.runtime.service.create_briefing([], [new], self.runtime.default_input["request"], [])
        self.window.refresh_state()
        calendar = self.window.calendar_widget
        calendar.scope_choice.setCurrentIndex(1)
        calendar.select_festival(previous)
        self.assertFalse(self.window.calendar_add_candidate.isEnabled())
        self.assertNotIn(new, calendar.festivals)

    def test_calendar_summaries_show_attributed_photo_or_labeled_illustration(self):
        calendar = self.window.calendar_widget
        calendar.set_festivals([
            {"name": "서울빛초롱축제", "start_date": "2026-05-01"},
            {"name": "다른 축제", "start_date": "2026-05-02"},
        ])
        calendar.set_period(date(2026, 5, 1), date(2026, 5, 2))
        results = self.window.calendar_result_list
        photos = {}
        for i in range(results.count()):
            item = results.item(i)
            card = results.itemWidget(item)
            assert card is not None
            thumb = card.findChild(QLabel, "festival-thumbnail")
            assert thumb is not None
            self.assertFalse(thumb.pixmap().isNull())
            photos[item.data(Qt.ItemDataRole.UserRole)["name"]] = thumb.toolTip()
        self.assertIn("CC BY-SA 2.0", photos["서울빛초롱축제"])
        self.assertIn("2014", photos["서울빛초롱축제"])
        self.assertIn("일러스트", photos["다른 축제"])

    def _use_calendar_photo_fixtures(self):
        # Keep tests independent of editorial photos that are not redistributed.
        folder = Path(self.tempdir.name) / "calendar-photo-fixtures"
        folder.mkdir()
        names = sorted({asset["filename"] for asset in CALENDAR_EDITION_IMAGES.values()})
        for index, name in enumerate(names):
            pixels = QImage(48, 30, QImage.Format.Format_RGB32)
            pixels.fill(QColor.fromHsv((index * 41) % 360, 220, 200))
            self.assertTrue(pixels.save(str(folder / name)))

        def photo_path(name):
            return folder / name if name in names else report_asset_path(name)

        for target in ("foursight.report_assets.report_asset_path", "foursight.desktop.report_asset_path"):
            override = patch(target, photo_path)
            override.start()
            self.addCleanup(override.stop)

    def test_calendar_cards_use_an_image_of_the_matching_edition(self):
        self._use_calendar_photo_fixtures()
        events = [
            ("어천절 대제전", "2026-05-01", "현장 사진"),
            ("2026 S1472 어린이주간", "2026-05-09", "공식 포스터"),
            ("2026 관악책빵축제", "2026-05-09", "현장 사진"),
            ("2026 D.FESTA 대학로 거리공연축제", "2026-05-16", "공식 포스터"),
            ("어천절 대제전", "2026-05-22", "일러스트"),
        ]
        calendar = self.window.calendar_widget
        calendar.set_festivals([{"name": name, "start_date": start} for name, start, _ in events])
        calendar.set_period(date(2026, 5, 1), date(2026, 5, 31))
        cards = self.window.calendar_result_list
        expected = {(name, start): kind for name, start, kind in events}
        seen = set()
        self.assertEqual(cards.count(), len(expected))
        for index in range(cards.count()):
            item = cards.item(index)
            row = item.data(Qt.ItemDataRole.UserRole)
            card = cards.itemWidget(item)
            assert card is not None
            thumb = card.findChild(QLabel, "festival-thumbnail")
            assert thumb is not None
            self.assertIn(expected[(row["name"], row["start_date"])], thumb.toolTip())
            self.assertFalse(thumb.pixmap().isNull())
            image = thumb.pixmap().toImage()
            seen.add(bytes(image.bits()))
        self.assertEqual(len(seen), len(expected))

    def test_verified_winter_cards_show_distinct_attributed_prior_edition_photos(self):
        self._use_calendar_photo_fixtures()
        self.runtime.database.execute("UPDATE briefings SET created_at = ?", ("2026-12-31",))
        self.runtime.ensure_verified_snapshot()
        self.window.refresh_state()
        calendar = self.window.calendar_widget
        calendar.set_period(date(2027, 1, 1), date(2027, 1, 31))
        cards = self.window.calendar_result_list
        self.assertEqual(cards.count(), 3)
        sources = {
            "평창송어축제": "newsis.com",
            "홍천강 꽁꽁축제": "hccf.or.kr",
            "얼음나라화천 산천어축제": "news1.kr",
        }
        pixels = set()
        for index in range(cards.count()):
            item = cards.item(index)
            row = item.data(Qt.ItemDataRole.UserRole)
            card = cards.itemWidget(item)
            assert card is not None
            thumb = card.findChild(QLabel, "festival-thumbnail")
            assert thumb is not None
            self.assertIn("2026 현장 사진", thumb.toolTip())
            self.assertFalse(thumb.pixmap().isNull())
            image = thumb.pixmap().toImage()
            pixels.add(bytes(image.bits()))
            calendar.select_festival(row)
            self.assertIn(sources[row["name"]], self.window.calendar_photo_credit.text())
        self.assertEqual(len(pixels), 3)

    def test_calendar_and_results_fit_minimum_window(self):
        self.window.navigation.setCurrentIndex(1)
        self.window.resize(1180, 720)
        self.window.show()
        self.app.processEvents()
        calendar = self.window.calendar_widget
        self.assertTrue(calendar.results_list.isHidden())
        self.assertTrue(calendar.day_cells[-1].isVisible())
        self.assertLess(calendar.day_cells[-1].mapTo(self.window, calendar.day_cells[-1].rect().bottomRight()).y(), 720)
        right = self.window.calendar_result_list
        self.assertLess(right.mapTo(self.window, right.rect().bottomRight()).x(), 1180)

    def test_multiday_festival_uses_one_continuous_bar_per_week(self):
        from PySide6.QtWidgets import QToolButton

        widget = self.window.calendar_widget
        widget.set_festivals([{"name": "연속 축제", "start_date": "2026-05-01", "end_date": "2026-05-04"}])
        widget.set_period(date(2026, 5, 1), date(2026, 5, 5))
        bars = widget.findChildren(QToolButton, "festival-span")
        self.assertEqual(len(bars), 2)
        self.assertEqual([widget.grid.getItemPosition(widget.grid.indexOf(bar))[3] for bar in bars], [2, 2])

    def test_period_excludes_outside_events_from_calendar_chips(self):
        from PySide6.QtWidgets import QToolButton

        calendar = self.window.calendar_widget
        calendar.set_festivals([{"name": "늦봄 행사", "start_date": "2026-05-20"}])
        calendar.set_period(date(2026, 5, 1), date(2026, 5, 1))
        self.assertFalse(any(button.text() == "늦봄 행사" for button in calendar.findChildren(QToolButton)))

    def test_archive_evidence_comes_from_the_selected_edition_snapshot(self):
        service = self.runtime.service
        request = self.runtime.default_input["request"]
        editions = [{"name": "봄 축제", "start_date": f"{year}-05-01"} for year in (2024, 2025)]
        for year, row in zip((2024, 2025), editions):
            service.create_briefing([{"title": f"{year}년 봄 축제 공지", "related_festivals": ["봄 축제"]}], [row], request, [])
        service.create_briefing([], [], request, [])
        self.window.refresh_state()
        self.window.calendar_widget.scope_choice.setCurrentIndex(1)
        self.window.calendar_widget.select_festival(editions[0])
        articles = self.window.calendar_related_articles.toPlainText()
        self.assertIn("2024년 봄 축제 공지", articles)
        self.assertNotIn("2025년 봄 축제 공지", articles)

    def test_archive_keeps_identical_venue_labels_separate_by_id_and_address(self):
        service = self.runtime.service
        request = self.runtime.default_input["request"]
        base = {"name": "봄 축제", "start_date": "2025-05-01", "venue": "시민광장"}
        editions = [dict(base, id="a", address="서울"), dict(base, id="b", address="서울"),
                    dict(base, id="a", address="부산")]
        for index, row in enumerate(editions):
            service.create_briefing([{"title": f"자료 {index}", "related_festivals": [row["name"]]}], [row], request, [])
        service.create_briefing([], [], request, [])
        self.window.refresh_state()
        widget = self.window.calendar_widget
        widget.scope_choice.setCurrentIndex(1)
        widget.set_period(date(2025, 5, 1), date(2025, 5, 1))
        self.assertEqual(len(widget.result_rows), 3)
        for results in (widget.results_list, self.window.calendar_result_list):
            labels = {}
            for index in range(results.count()):
                item = results.item(index)
                record = item.data(Qt.ItemDataRole.UserRole)
                if record.get("name") == base["name"] and record.get("id"):
                    labels[(record["id"], record["address"])] = item.text()
            self.assertEqual(len(set(labels.values())), 3)
            for (festival_id, address), label in labels.items():
                self.assertIn(f"ID: {festival_id}", label)
                self.assertIn(address, label)
        for index, row in enumerate(editions):
            widget.select_festival(row)
            self.assertIn(f"자료 {index}", self.window.calendar_related_articles.toPlainText())
            for other in set(range(3)) - {index}:
                self.assertNotIn(f"자료 {other}", self.window.calendar_related_articles.toPlainText())

    def test_same_name_editions_cannot_be_implicitly_selected_together(self):
        service = self.runtime.service
        rows = [{"name": "봄 축제", "start_date": f"{year}-05-01"} for year in (2026, 2027)]
        briefing = service.create_briefing([], rows, self.runtime.default_input["request"], [])
        self.window.refresh_state()
        self.window.calendar_widget.select_festival(rows[1])
        self.assertFalse(self.window.calendar_add_candidate.isEnabled())
        self.assertFalse(any(check.isEnabled() for check in self.window.recommendation_radios))
        with self.assertRaisesRegex(ValueError, "동명"):
            service.set_briefing_festival_selection(briefing["id"], ["봄 축제"])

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


    def test_approved_plan_workspace_lists_and_switches_standard_documents(self):
        self.runtime.service.select_briefing_festival(
            self.briefing["id"], self.briefing["payload"]["festivals"][0]["name"]
        )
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

    def test_pipeline_numbers_and_connectors_fit_minimum_window(self):
        self.window.resize(1180, 720)
        self.window.show()
        self.app.processEvents()
        flow = self.window.findChild(QWidget, "agent-workflow")
        assert flow is not None
        stages = self.window.pipeline_stages
        numbers = [label.text() for stage in stages
                   for label in stage.findChildren(QLabel, "pipeline-step-number")]
        self.assertEqual(numbers, ["01", "02", "03", "04", "05"])
        links = flow.findChildren(QWidget, "pipeline-connector")
        self.assertEqual(len(links), 4)
        for left, link, right in zip(stages, links, stages[1:]):
            self.assertTrue(link.isVisible())
            self.assertLess(left.geometry().right(), link.x())
            self.assertLess(link.geometry().right(), right.x())
        self.assertLess(stages[-1].geometry().right(), flow.width())

    def test_evidence_flow_counts_only_usable_program_attendance_records(self):
        data = self.runtime.default_input
        self.runtime.service.create_briefing(
            news=[],
            festivals=[],
            request=data["request"],
            analogs=[{"festival_visitors": 12000, "source": "축제 결과보고서"}],
        )
        self.window.refresh_state()
        self.assertEqual(self.window.approval_evidence_visual.counts, (0, 0, 0))
        self.assertEqual(self.window.approval_kpi_actuals.value_label.text(), "0")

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
        self.window.approval_demand_visual.set_values(54, 64, 74, 80, actual_values=[55, 72, 500])
        visible_max = self.window.approval_demand_visual.viewRange()[0][1]
        self.assertGreaterEqual(visible_max, 500)

    def test_conversation_drives_orchestrator_and_approval_gate(self):
        self.window.chat_input.setText("오늘 아침 브리핑 보여줘")
        self.window.submit_chat()
        self.app.processEvents()
        self.assertIn("프로그램 참여 범위", self.window.last_agent_message.text())
        self.assertFalse(self.window.approve_button.isEnabled())
        self.assertFalse(self.window.create_plan_button.isEnabled())

        self.window.recommendation_radios[0].click()
        self.app.processEvents()
        self.assertTrue(self.window.approve_button.isEnabled())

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
            for persona_id in ("boost", "buddy", "lumi", "safe")
        ]
        self.assertFalse(any(card is None for card in cards))
        cards = [card for card in cards if card is not None]
        self.assertLess(cards[0].geometry().x(), cards[1].geometry().x())
        self.assertLess(cards[0].geometry().y(), cards[2].geometry().y())
        combined = " ".join(label.text() for card in cards for label in card.findChildren(QLabel))
        for label in ("부스트", "버디", "루미", "세이프"):
            self.assertIn(label, combined)
        for rank in ("1순위", "2순위", "3순위", "4순위"):
            self.assertIn(rank, combined)

    def test_persona_settings_screen_edits_and_saves_master_data(self):
        self.window.navigation.setCurrentIndex(3)
        self.app.processEvents()

        self.assertEqual(self.window.workspace.currentWidget().objectName(), "persona-settings-workspace")
        self.assertEqual(self.window.page_title.text(), "기준정보 설정")
        self.assertEqual(self.window.master_data_tabs.count(), 2)
        self.assertEqual(
            [self.window.master_data_tabs.tabText(index) for index in range(2)],
            ["사용자 설정", "페르소나 설정"],
        )
        self.assertFalse(self.window.master_data_tabs.tabBar().expanding())
        self.assertLess(
            self.window.master_data_tabs.tabBar().sizeHint().width(),
            self.window.master_data_tabs.width(),
        )
        self.assertEqual(set(self.window.persona_editors), {"boost", "buddy", "lumi", "safe"})
        boost_question = self.window.persona_editors["boost"]["question"]
        self.assertIn("더 많은 사람", boost_question.text())
        settings_card = self.window.findChild(QWidget, "persona-settings-boost")
        self.assertGreaterEqual(boost_question.width(), int(settings_card.width() * 0.55))

        boost_question.setText("더 넓은 참여층에게 어떻게 도달할까?")
        self.window._save_persona_settings()
        self.assertIn("저장", self.window.persona_settings_status.text())
        self.assertEqual(
            self.runtime.service.get_persona_definitions()[0]["question"],
            "더 넓은 참여층에게 어떻게 도달할까?",
        )

    def test_user_preference_tab_saves_six_answers_and_shows_ranked_personas(self):
        self.window.navigation.setCurrentIndex(3)
        self.window.master_data_tabs.setCurrentIndex(0)
        self.app.processEvents()

        self.assertEqual(len(self.window.preference_button_groups), 6)
        self.assertEqual(
            [len(group.buttons()) for group in self.window.preference_button_groups],
            [4, 4, 4, 4, 4, 4],
        )
        answers = ["safe", "safe", "buddy", "lumi", "boost", "safe"]
        for index, persona_id in enumerate(answers):
            self.window.preference_buttons[(index, persona_id)].setChecked(True)
        self.window.preference_buttons[(0, "boost")].setChecked(True)
        self.window._save_user_preference_settings()

        profile = self.runtime.service.get_user_preference_profile()
        self.assertTrue(profile["completed"])
        self.assertEqual(
            profile["answers"],
            [["boost", "safe"], ["safe"], ["buddy"], ["lumi"], ["boost"], ["safe"]],
        )
        self.assertIn("1순위", self.window.preference_ranking_labels[0].text())
        self.assertIn("세이프", self.window.preference_ranking_labels[0].text())
        self.assertIn("저장", self.window.preference_settings_status.text())


if __name__ == "__main__":
    unittest.main()
