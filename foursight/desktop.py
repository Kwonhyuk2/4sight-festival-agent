import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from PySide6.QtCharts import QBarCategoryAxis, QBarSeries, QBarSet, QChart, QChartView, QPieSeries, QValueAxis
from PySide6.QtCore import QObject, QMargins, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .app import Runtime
from .desktop_calendar import FestivalCalendarWidget, festival_date_range
from .paths import get_data_dir

GREEN = "#167A56"
GREEN_DARK = "#0B2D22"
GREEN_SOFT = "#DFF2E9"
INK = "#16251F"
MUTED = "#66756F"
BORDER = "#DCE5E0"
SURFACE = "#FFFFFF"
CANVAS = "#F3F7F5"
AMBER = "#D99527"

APP_STYLE = f"""
QMainWindow, QWidget#app-root {{ background: {CANVAS}; color: {INK}; }}
QFrame#sidebar {{ background: {GREEN_DARK}; border: none; }}
QLabel#brand {{ color: white; font-size: 30px; font-weight: 800; }}
QLabel#brand-sub {{ color: #9CC9B8; font-size: 10px; font-weight: 700; letter-spacing: 2px; }}
QListWidget#navigation {{ background: transparent; border: none; color: #C7DDD4; outline: none; font-size: 14px; }}
QListWidget#navigation::item {{ padding: 15px 14px; margin: 3px 10px; border-radius: 9px; }}
QListWidget#navigation::item:selected {{ background: {GREEN}; color: white; font-weight: 700; }}
QFrame.card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; }}
QLabel.section-title {{ font-size: 21px; font-weight: 750; color: {INK}; }}
QLabel.eyebrow {{ color: {GREEN}; font-size: 10px; font-weight: 800; letter-spacing: 2px; }}
QLabel.muted {{ color: {MUTED}; font-size: 12px; }}
QPushButton {{ min-height: 38px; padding: 0 16px; border-radius: 8px; border: 1px solid {BORDER}; background: white; color: {INK}; font-weight: 650; }}
QPushButton:hover {{ border-color: {GREEN}; color: {GREEN}; }}
QPushButton#primary-button {{ background: {GREEN}; color: white; border: none; }}
QPushButton#primary-button:disabled {{ background: #AFC7BD; }}
QLineEdit {{ min-height: 45px; border: 1px solid {BORDER}; border-radius: 10px; padding: 0 14px; background: white; font-size: 13px; }}
QTableWidget {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; gridline-color: #EDF2EF; selection-background-color: {GREEN_SOFT}; }}
QHeaderView::section {{ background: #EDF4F0; border: none; padding: 9px; color: {MUTED}; font-weight: 700; }}
QTextEdit {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; padding: 12px; }}
QScrollArea {{ border: none; background: transparent; }}
"""


class KpiCard(QFrame):
    def __init__(self, title: str, accent: str = GREEN, parent=None):
        super().__init__(parent)
        self.setProperty("class", "card")
        self.setStyleSheet(
            f"QFrame {{background:white;border:1px solid {BORDER};border-radius:13px;}}"
            f"QLabel#value {{color:{accent};font-size:27px;font-weight:800;border:none;}}"
            f"QLabel#caption {{color:{MUTED};font-size:11px;font-weight:650;border:none;}}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 14, 17, 14)
        self.value_label = QLabel("–")
        self.value_label.setObjectName("value")
        caption = QLabel(title)
        caption.setObjectName("caption")
        layout.addWidget(self.value_label)
        layout.addWidget(caption)


class WorkerSignals(QObject):
    completed = Signal(object)
    failed = Signal(str)


class FunctionWorker(QRunnable):
    def __init__(self, function):
        super().__init__()
        self.function = function
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            result = self.function()
        except Exception as error:
            self.signals.failed.emit(str(error))
        else:
            self.signals.completed.emit(result)


class FourSightDesktopWindow(QMainWindow):
    """Native cross-platform workspace for the 4Sight agent workflow."""

    def __init__(self, runtime: Runtime):
        super().__init__()
        self.runtime = runtime
        self.thread_pool = QThreadPool.globalInstance()
        self.current_briefing: Optional[Dict[str, Any]] = None
        self.last_agent_message: Optional[QLabel] = None
        self.setObjectName("foursight-desktop-app")
        self.setWindowTitle("4Sight · Festival Intelligence")
        self.resize(1440, 900)
        self.setMinimumSize(1180, 720)
        self.setStyleSheet(APP_STYLE)
        self._build_shell()
        self.refresh_state()

    def _build_shell(self):
        root = QWidget()
        root.setObjectName("app-root")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(235)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 28, 18, 22)
        brand = QLabel("4Sight")
        brand.setObjectName("brand")
        brand_sub = QLabel("FESTIVAL INTELLIGENCE")
        brand_sub.setObjectName("brand-sub")
        side.addWidget(brand)
        side.addWidget(brand_sub)
        side.addSpacing(30)
        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")
        for label in ("◉  오케스트레이터", "▥  브리핑 대시보드", "▦  축제 캘린더", "✓  승인 기획서"):
            self.navigation.addItem(QListWidgetItem(label))
        self.navigation.setCurrentRow(0)
        side.addWidget(self.navigation)
        side.addStretch()
        version = QLabel("Native desktop · v0.2")
        version.setStyleSheet("color:#7FA99A;font-size:10px;")
        side.addWidget(version)
        shell.addWidget(sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(28, 22, 28, 24)
        content_layout.setSpacing(14)
        top = QHBoxLayout()
        title_box = QVBoxLayout()
        eyebrow = QLabel("4SIGHT DECISION WORKSPACE")
        eyebrow.setProperty("class", "eyebrow")
        self.page_title = QLabel("대화로 시작하는 지역 축제 기획")
        self.page_title.setStyleSheet(f"font-size:25px;font-weight:800;color:{INK};")
        title_box.addWidget(eyebrow)
        title_box.addWidget(self.page_title)
        top.addLayout(title_box)
        top.addStretch()
        self.refresh_button = QPushButton("새로고침")
        self.refresh_button.clicked.connect(self.refresh_state)
        self.run_button = QPushButton("지금 브리핑 실행")
        self.run_button.setObjectName("primary-button")
        self.run_button.clicked.connect(self.run_morning_async)
        top.addWidget(self.refresh_button)
        top.addWidget(self.run_button)
        content_layout.addLayout(top)
        self.data_mode_badge = QLabel("시연용 데이터 · 실제 의사결정 및 대외 제출에 사용하지 마세요")
        self.data_mode_badge.setWordWrap(True)
        self.data_mode_badge.setStyleSheet(
            "background:#FFF1D6;color:#8A4D00;border:1px solid #E7B85C;"
            "padding:9px 13px;border-radius:8px;font-weight:800;"
        )
        self.data_mode_badge.hide()
        content_layout.addWidget(self.data_mode_badge)

        self.workspace = QStackedWidget()
        self.workspace.addWidget(self._build_orchestrator_workspace())
        self.workspace.addWidget(self._build_briefing_workspace())
        self.workspace.addWidget(self._build_calendar_workspace())
        self.workspace.addWidget(self._build_planning_workspace())
        content_layout.addWidget(self.workspace, 1)
        shell.addWidget(content, 1)
        self.navigation.currentRowChanged.connect(self._navigate)

    def _navigate(self, index: int):
        self.workspace.setCurrentIndex(index)
        titles = (
            "대화로 시작하는 지역 축제 기획",
            "오늘의 축제 인텔리전스",
            "월별 지역 축제 캘린더",
            "승인된 근거로 만드는 기획서",
        )
        self.page_title.setText(titles[max(0, index)])

    def _card(self, layout=None, name: str = ""):
        card = QFrame()
        card.setProperty("class", "card")
        if name:
            card.setObjectName(name)
        if layout is not None:
            card.setLayout(layout)
        return card

    def _build_pipeline(self):
        frame = self._card()
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(18, 14, 18, 14)
        stages = (
            ("01", "요청 이해", "Orchestrator"),
            ("02", "뉴스·행사", "Market Agent"),
            ("03", "수요예측", "Demand Agent"),
            ("04", "제약검증", "Risk Agent"),
            ("05", "담당자 승인", "Human Gate"),
        )
        self.pipeline_labels = []
        for index, (number, label, agent) in enumerate(stages):
            stage = QFrame()
            stage.setStyleSheet(f"QFrame{{background:{GREEN_SOFT if index == 0 else '#F5F8F6'};border:none;border-radius:9px;}}")
            box = QVBoxLayout(stage)
            box.setContentsMargins(13, 9, 13, 9)
            top = QLabel(f"{number}  {label}")
            top.setStyleSheet(f"color:{GREEN if index == 0 else INK};font-weight:750;font-size:12px;")
            sub = QLabel(agent)
            sub.setStyleSheet(f"color:{MUTED};font-size:9px;")
            box.addWidget(top)
            box.addWidget(sub)
            self.pipeline_labels.append(stage)
            layout.addWidget(stage)
            if index < len(stages) - 1:
                arrow = QLabel("→")
                arrow.setStyleSheet(f"color:{MUTED};font-weight:700;")
                layout.addWidget(arrow)
        return frame

    def _build_orchestrator_workspace(self):
        page = QWidget()
        page.setObjectName("orchestrator-workspace")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        layout.addWidget(self._build_pipeline())

        columns = QHBoxLayout()
        columns.setSpacing(13)
        chat_card = self._card()
        chat_layout = QVBoxLayout(chat_card)
        chat_layout.setContentsMargins(18, 17, 18, 17)
        heading = QLabel("대화형 오케스트레이터")
        heading.setProperty("class", "section-title")
        helper = QLabel("브리핑을 조회하고 번호를 지정해 승인한 뒤 기획서를 생성합니다.")
        helper.setProperty("class", "muted")
        chat_layout.addWidget(heading)
        chat_layout.addWidget(helper)
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setMinimumHeight(320)
        self.chat_body = QWidget()
        self.chat_messages = QVBoxLayout(self.chat_body)
        self.chat_messages.setAlignment(Qt.AlignTop)
        self.chat_messages.setSpacing(9)
        self.chat_scroll.setWidget(self.chat_body)
        chat_layout.addWidget(self.chat_scroll, 1)
        self._append_message("agent", "안녕하세요. 오늘 브리핑 조회, 승인, 기획서 생성을 요청할 수 있습니다.")
        composer = QHBoxLayout()
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("예: 오늘 아침 브리핑 보여줘")
        self.chat_input.returnPressed.connect(self.submit_chat)
        send = QPushButton("요청 보내기")
        send.setObjectName("primary-button")
        send.clicked.connect(self.submit_chat)
        composer.addWidget(self.chat_input, 1)
        composer.addWidget(send)
        chat_layout.addLayout(composer)
        columns.addWidget(chat_card, 7)

        insight_card = self._card()
        insight_layout = QVBoxLayout(insight_card)
        insight_layout.setContentsMargins(18, 17, 18, 17)
        title = QLabel("브리핑 스냅샷")
        title.setProperty("class", "section-title")
        insight_layout.addWidget(title)
        self.snapshot_title = QLabel("브리핑 없음")
        self.snapshot_title.setWordWrap(True)
        self.snapshot_title.setStyleSheet(f"font-size:15px;font-weight:700;color:{INK};")
        insight_layout.addWidget(self.snapshot_title)
        self.snapshot_summary = QLabel("브리핑을 실행하면 핵심 지표와 수요 범위가 표시됩니다.")
        self.snapshot_summary.setWordWrap(True)
        self.snapshot_summary.setProperty("class", "muted")
        insight_layout.addWidget(self.snapshot_summary)
        self.orchestrator_chart = QChartView(self._new_demand_chart(compact=True))
        self.orchestrator_chart.setRenderHint(QPainter.Antialiasing)
        self.orchestrator_chart.setMinimumHeight(210)
        insight_layout.addWidget(self.orchestrator_chart)
        self.approval_status = QLabel("검토 대기")
        self.approval_status.setStyleSheet(f"background:{GREEN_SOFT};color:{GREEN};padding:8px 12px;border-radius:8px;font-weight:750;")
        insight_layout.addWidget(self.approval_status)
        self.approve_button = QPushButton("현재 브리핑 승인")
        self.approve_button.clicked.connect(self.approve_current)
        self.create_plan_button = QPushButton("승인 근거로 기획서 생성")
        self.create_plan_button.setObjectName("primary-button")
        self.create_plan_button.clicked.connect(self.create_plan)
        insight_layout.addWidget(self.approve_button)
        insight_layout.addWidget(self.create_plan_button)
        insight_layout.addStretch()
        columns.addWidget(insight_card, 4)
        layout.addLayout(columns, 1)
        return page

    def _build_briefing_workspace(self):
        page = QWidget()
        page.setObjectName("briefing-workspace")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        kpis = QHBoxLayout()
        self.kpi_news = KpiCard("수집 뉴스")
        self.kpi_festivals = KpiCard("유사 축제·행사")
        self.kpi_demand = KpiCard("예상 프로그램 참여", AMBER)
        self.kpi_capacity = KpiCard("승인 운영 정원")
        for card in (self.kpi_news, self.kpi_festivals, self.kpi_demand, self.kpi_capacity):
            kpis.addWidget(card)
        layout.addLayout(kpis)

        charts = QHBoxLayout()
        demand_card = self._card()
        demand_layout = QVBoxLayout(demand_card)
        title = QLabel("수요예측 범위와 운영 정원")
        title.setProperty("class", "section-title")
        demand_layout.addWidget(title)
        self.demand_chart = QChartView(self._new_demand_chart())
        self.demand_chart.setRenderHint(QPainter.Antialiasing)
        demand_layout.addWidget(self.demand_chart)
        charts.addWidget(demand_card, 3)

        evidence_card = self._card()
        evidence_layout = QVBoxLayout(evidence_card)
        title = QLabel("브리핑 근거 구성")
        title.setProperty("class", "section-title")
        evidence_layout.addWidget(title)
        self.evidence_series = QPieSeries()
        evidence_chart = QChart()
        evidence_chart.addSeries(self.evidence_series)
        evidence_chart.legend().setAlignment(Qt.AlignBottom)
        evidence_chart.setBackgroundVisible(False)
        evidence_chart.setMargins(QMargins(0, 0, 0, 0))
        self.evidence_chart = QChartView(evidence_chart)
        self.evidence_chart.setRenderHint(QPainter.Antialiasing)
        evidence_layout.addWidget(self.evidence_chart)
        charts.addWidget(evidence_card, 2)
        layout.addLayout(charts, 4)

        tables = QHBoxLayout()
        self.news_table = self._table(("뉴스 제목", "출처"))
        self.festival_table = self._table(("행사명", "장소", "기준일"))
        tables.addWidget(self._table_card("시장·뉴스 근거", self.news_table), 1)
        tables.addWidget(self._table_card("공공 축제·행사", self.festival_table), 1)
        layout.addLayout(tables, 5)
        return page

    def _build_calendar_workspace(self):
        page = QWidget()
        page.setObjectName("calendar-workspace")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        calendar_card = self._card()
        calendar_layout = QVBoxLayout(calendar_card)
        calendar_layout.setContentsMargins(18, 16, 18, 16)
        heading = QLabel("축제 일정 한눈에 보기")
        heading.setProperty("class", "section-title")
        helper = QLabel("월별 축제를 선택하면 위치·규모·기간과 주요 일정을 확인할 수 있습니다.")
        helper.setProperty("class", "muted")
        calendar_layout.addWidget(heading)
        calendar_layout.addWidget(helper)
        self.calendar_widget = FestivalCalendarWidget()
        self.calendar_widget.festival_selected.connect(self._show_calendar_detail)
        calendar_layout.addWidget(self.calendar_widget, 1)
        layout.addWidget(calendar_card, 7)

        detail_card = self._card()
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(20, 20, 20, 20)
        eyebrow = QLabel("SELECTED FESTIVAL")
        eyebrow.setProperty("class", "eyebrow")
        detail_layout.addWidget(eyebrow)
        self.calendar_detail_title = QLabel("축제를 선택해 주세요")
        self.calendar_detail_title.setWordWrap(True)
        self.calendar_detail_title.setStyleSheet(f"font-size:22px;font-weight:800;color:{INK};")
        detail_layout.addWidget(self.calendar_detail_title)
        detail_layout.addSpacing(8)
        self.calendar_detail_period = self._detail_line("기간", "정보 없음")
        self.calendar_detail_location = self._detail_line("위치·장소", "정보 없음")
        self.calendar_detail_scale = self._detail_line("행사 규모", "정보 없음")
        self.calendar_detail_organizer = self._detail_line("주최기관", "정보 없음")
        for widget in (
            self.calendar_detail_period,
            self.calendar_detail_location,
            self.calendar_detail_scale,
            self.calendar_detail_organizer,
        ):
            detail_layout.addWidget(widget)
        description_label = QLabel("주요 일정·내용")
        description_label.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:800;")
        detail_layout.addWidget(description_label)
        self.calendar_detail_description = QLabel("정보 없음")
        self.calendar_detail_description.setWordWrap(True)
        self.calendar_detail_description.setStyleSheet(
            f"background:#F4F8F6;color:{INK};padding:12px;border-radius:8px;font-size:12px;"
        )
        detail_layout.addWidget(self.calendar_detail_description)
        detail_layout.addStretch()
        layout.addWidget(detail_card, 3)
        return page

    def _detail_line(self, title: str, value: str):
        label = QLabel(f"{title}\n{value}")
        label.setWordWrap(True)
        label.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN_DARK};padding:10px 12px;border-radius:8px;font-size:12px;"
        )
        label.setProperty("detail-title", title)
        return label

    def _show_calendar_detail(self, festival):
        self.calendar_detail_title.setText(festival.get("name") or "이름 없는 축제")
        date_range = festival_date_range(festival)
        period = (
            f"{date_range[0].isoformat()} ~ {date_range[1].isoformat()}"
            if date_range
            else "정보 없음"
        )
        venue_parts = [festival.get("address", ""), festival.get("venue", "")]
        location = " · ".join(part for part in venue_parts if part) or "정보 없음"
        scale = festival.get("scale") or festival.get("scale_description") or "정보 없음"
        organizer = festival.get("organizer") or "정보 없음"
        description = festival.get("description") or festival.get("schedule") or "정보 없음"
        self.calendar_detail_period.setText(f"기간\n{period}")
        self.calendar_detail_location.setText(f"위치·장소\n{location}")
        self.calendar_detail_scale.setText(f"행사 규모\n{scale}")
        self.calendar_detail_organizer.setText(f"주최기관\n{organizer}")
        self.calendar_detail_description.setText(description)

    def _reset_calendar_detail(self):
        self.calendar_detail_title.setText("축제를 선택해 주세요")
        self.calendar_detail_period.setText("기간\n정보 없음")
        self.calendar_detail_location.setText("위치·장소\n정보 없음")
        self.calendar_detail_scale.setText("행사 규모\n정보 없음")
        self.calendar_detail_organizer.setText("주최기관\n정보 없음")
        self.calendar_detail_description.setText("정보 없음")

    def _build_planning_workspace(self):
        page = QWidget()
        page.setObjectName("planning-workspace")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        gate = self._card()
        gate_layout = QVBoxLayout(gate)
        gate_layout.setContentsMargins(20, 20, 20, 20)
        heading = QLabel("담당자 승인 게이트")
        heading.setProperty("class", "section-title")
        gate_layout.addWidget(heading)
        self.plan_gate_status = QLabel("브리핑 검토 대기")
        self.plan_gate_status.setWordWrap(True)
        self.plan_gate_status.setStyleSheet(f"background:{GREEN_SOFT};color:{GREEN};padding:14px;border-radius:9px;font-weight:700;")
        gate_layout.addWidget(self.plan_gate_status)
        gate_layout.addWidget(QLabel("Agent는 근거·예측·대안을 만들고, 담당자가 조건과 최종안을 승인합니다."))
        gate_layout.addStretch()
        open_brief = QPushButton("브리핑 대시보드에서 검토")
        open_brief.clicked.connect(lambda: self.navigation.setCurrentRow(1))
        gate_layout.addWidget(open_brief)
        layout.addWidget(gate, 2)

        plan_card = self._card()
        plan_layout = QVBoxLayout(plan_card)
        plan_layout.setContentsMargins(20, 20, 20, 20)
        heading = QLabel("추적 가능한 기획서")
        heading.setProperty("class", "section-title")
        plan_layout.addWidget(heading)
        self.plan_text = QTextEdit()
        self.plan_text.setReadOnly(True)
        self.plan_text.setPlaceholderText("승인된 브리핑을 기반으로 생성된 기획서가 여기에 표시됩니다.")
        plan_layout.addWidget(self.plan_text, 1)
        layout.addWidget(plan_card, 5)
        return page

    def _table(self, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for column in range(1, len(headers)):
            table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        return table

    def _table_card(self, title: str, table: QTableWidget):
        card = self._card()
        layout = QVBoxLayout(card)
        label = QLabel(title)
        label.setProperty("class", "section-title")
        layout.addWidget(label)
        layout.addWidget(table)
        return card

    def _new_demand_chart(self, compact: bool = False):
        self.demand_series = getattr(self, "demand_series", QBarSeries())
        if not compact:
            self.demand_series = QBarSeries()
        series = QBarSeries()
        chart = QChart()
        chart.addSeries(series)
        categories = QBarCategoryAxis()
        categories.append(["최소", "기준", "최대", "정원"])
        values = QValueAxis()
        values.setRange(0, 100)
        values.setLabelFormat("%d명")
        chart.addAxis(categories, Qt.AlignBottom)
        chart.addAxis(values, Qt.AlignLeft)
        series.attachAxis(categories)
        series.attachAxis(values)
        chart.legend().setVisible(False)
        chart.setBackgroundVisible(False)
        chart.setMargins(QMargins(0, 0, 0, 0))
        if not compact:
            self.demand_series = series
        else:
            self.snapshot_demand_series = series
        return chart

    def _set_demand_series(self, series: QBarSeries, values):
        series.clear()
        bar = QBarSet("참여자")
        bar.setColor(QColor(GREEN))
        bar.append([float(value) for value in values])
        series.append(bar)
        axes = series.chart().axes(Qt.Vertical)
        if axes:
            axes[0].setRange(0, max(100, max(values) + 10))

    def _append_message(self, role: str, text: str):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setMaximumWidth(650)
        if role == "user":
            label.setStyleSheet(f"background:{GREEN};color:white;padding:11px 14px;border-radius:11px;font-size:12px;")
            alignment = Qt.AlignRight
        else:
            label.setStyleSheet(f"background:#EEF4F1;color:{INK};padding:11px 14px;border-radius:11px;font-size:12px;")
            alignment = Qt.AlignLeft
            self.last_agent_message = label
        row = QHBoxLayout()
        if alignment == Qt.AlignRight:
            row.addStretch()
        row.addWidget(label)
        if alignment == Qt.AlignLeft:
            row.addStretch()
        self.chat_messages.addLayout(row)
        return label

    def submit_chat(self):
        message = self.chat_input.text().strip()
        if not message:
            return
        self._append_message("user", message)
        self.chat_input.clear()
        try:
            response = self.runtime.controller.chat({"message": message})
            self._append_message("agent", response.get("message", "요청을 처리했습니다."))
        except Exception as error:
            self._append_message("agent", f"요청을 처리하지 못했습니다: {error}")
        self.refresh_state()
        self.chat_scroll.verticalScrollBar().setValue(self.chat_scroll.verticalScrollBar().maximum())

    def refresh_state(self):
        state = self.runtime.controller.state()
        briefings = state.get("briefings", [])
        plans = state.get("plans", [])
        self.current_briefing = briefings[0] if briefings else None
        if not self.current_briefing:
            self._clear_state()
            return
        briefing = self.current_briefing
        payload = briefing.get("payload", {})
        is_demo = payload.get("data_mode") == "demo"
        self.data_mode_badge.setVisible(is_demo)
        news = payload.get("news", [])
        festivals = payload.get("festivals", [])
        forecast = payload.get("forecast", {})
        demand_range = forecast.get("range") or [0, 0]
        point = forecast.get("point", 0)
        capacity = forecast.get("capacity", 0)
        self.kpi_news.value_label.setText(str(len(news)))
        self.kpi_festivals.value_label.setText(str(len(festivals)))
        self.kpi_demand.value_label.setText(f"{demand_range[0]}–{demand_range[1]}명" if forecast.get("status") == "estimated" else "보류")
        self.kpi_capacity.value_label.setText(f"{capacity}명" if capacity else "–")
        self.snapshot_title.setText(f"#{briefing['id']} · {briefing['title']}")
        self.snapshot_summary.setText(briefing["summary"])
        values = [demand_range[0], point, demand_range[1], capacity]
        self._set_demand_series(self.demand_series, values)
        self._set_demand_series(self.snapshot_demand_series, values)
        self.evidence_series.clear()
        if news:
            self.evidence_series.append("뉴스", len(news))
        if festivals:
            self.evidence_series.append("공공 행사", len(festivals))
        analogs = payload.get("analogs", [])
        if analogs:
            self.evidence_series.append("프로그램 실적", len(analogs))
        self._populate_news(news)
        self._populate_festivals(festivals)
        self.calendar_widget.set_festivals(festivals)
        if festivals:
            self._show_calendar_detail(festivals[0])
        else:
            self._reset_calendar_detail()
        approved = briefing.get("status") == "approved"
        self.approve_button.setEnabled(not approved)
        self.create_plan_button.setEnabled(approved)
        if approved:
            approval = f"승인 완료 · {briefing.get('approved_by', '')} · {briefing.get('approved_at', '')}"
            if is_demo:
                approval = "시연용 데이터 · " + approval
            self.approval_status.setText(approval)
            self.plan_gate_status.setText(approval)
        else:
            prefix = "시연용 데이터 · " if is_demo else ""
            self.approval_status.setText(prefix + "검토 대기 · 담당자 승인이 필요합니다")
            self.plan_gate_status.setText(prefix + "브리핑 검토 대기 · 승인 전에는 기획서를 생성할 수 없습니다")
        if plans:
            self.plan_text.setMarkdown(plans[0].get("content", ""))

    def _clear_state(self):
        for card in (self.kpi_news, self.kpi_festivals, self.kpi_demand, self.kpi_capacity):
            card.value_label.setText("–")
        self.approve_button.setEnabled(False)
        self.create_plan_button.setEnabled(False)
        self.calendar_widget.set_festivals([])
        self._reset_calendar_detail()
        self.data_mode_badge.hide()

    def _populate_news(self, rows):
        self.news_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            self.news_table.setItem(row, 0, QTableWidgetItem(item.get("title", "")))
            self.news_table.setItem(row, 1, QTableWidgetItem(item.get("source", "")))

    def _populate_festivals(self, rows):
        self.festival_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            self.festival_table.setItem(row, 0, QTableWidgetItem(item.get("name", "")))
            self.festival_table.setItem(row, 1, QTableWidgetItem(item.get("venue", item.get("address", ""))))
            self.festival_table.setItem(row, 2, QTableWidgetItem(item.get("reference_date", "")))

    def approve_current(self):
        if not self.current_briefing:
            return
        self.runtime.service.approve_briefing(self.current_briefing["id"], "4Sight 데스크톱 사용자")
        self.refresh_state()

    def create_plan(self):
        if not self.current_briefing:
            return
        plan = self.runtime.service.create_plan(self.current_briefing["id"])
        self.plan_text.setMarkdown(plan.get("content", ""))
        self.navigation.setCurrentRow(3)
        self.refresh_state()

    def run_morning_async(self):
        self.run_button.setEnabled(False)
        self.run_button.setText("Agent 실행 중…")
        worker = FunctionWorker(self.runtime.run_morning)
        worker.signals.completed.connect(self._morning_completed)
        worker.signals.failed.connect(self._morning_failed)
        self.thread_pool.start(worker)

    def _morning_completed(self, result):
        self.run_button.setEnabled(True)
        self.run_button.setText("지금 브리핑 실행")
        self.refresh_state()
        self._append_message("agent", result.get("summary", "새 브리핑을 생성했습니다."))

    def _morning_failed(self, message: str):
        self.run_button.setEnabled(True)
        self.run_button.setText("지금 브리핑 실행")
        self._append_message("agent", f"브리핑 실행 중 오류가 발생했습니다: {message}")


def ensure_demo_briefing(runtime: Runtime):
    """Seed one offline briefing so a fresh installed app is immediately usable."""
    existing = runtime.service.latest_briefing()
    if existing:
        return existing
    data = runtime.default_input
    demo_request = dict(data["request"])
    demo_request["data_mode"] = "demo"
    demo_request["data_notice"] = "번들 시연 데이터 · 실제 의사결정 사용 금지"
    return runtime.service.create_briefing(
        news=[],
        festivals=data["festivals"],
        request=demo_request,
        analogs=data["analogs"],
    )


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("4Sight")
    app.setOrganizationName("4Sight Project")
    runtime = Runtime(get_data_dir() / "data" / "foursight.db")
    ensure_demo_briefing(runtime)
    window = FourSightDesktopWindow(runtime)
    window.show()
    if os.environ.get("FOURSIGHT_DESKTOP_SMOKE_TEST") == "1":
        QTimer.singleShot(500, app.quit)
    exit_code = app.exec()
    runtime.database.close()
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
