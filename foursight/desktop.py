import os
import re
import sys
from html import escape
from typing import Any, Dict, Optional

import qtawesome as qta
import pyqtgraph as pg
from PySide6.QtCharts import QBarCategoryAxis, QBarSeries, QBarSet, QChart, QChartView, QValueAxis
from PySide6.QtCore import QObject, QMargins, QPointF, QRunnable, QRectF, Qt, QThreadPool, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPen, QTextDocument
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
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .app import Runtime
from .desktop_calendar import FestivalCalendarWidget, festival_date_range
from .forecast import usable_program_analogs
from .paths import get_data_dir, team_role_map_path, team_role_map_pdf_path
from .report_assets import REPORT_IMAGES, report_asset_path

GREEN = "#B44932"
GREEN_DARK = "#3A1C16"
GREEN_SOFT = "#F8E4DC"
INK = "#2B1C18"
MUTED = "#74635D"
BORDER = "#E8D9D2"
SURFACE = "#FFFDFC"
CANVAS = "#FBF6F1"
AMBER = "#8A3B29"

APP_STYLE = f"""
QMainWindow, QWidget#app-root {{ background: {CANVAS}; color: {INK}; }}
QFrame#sidebar {{ background: {GREEN_DARK}; border: none; }}
QLabel#brand {{ color: white; font-size: 30px; font-weight: 800; }}
QLabel#brand-sub {{ color: #E7B7A8; font-size: 10px; font-weight: 700; letter-spacing: 2px; }}
QListWidget#navigation {{ background: transparent; border: none; color: #E8CEC5; outline: none; font-size: 14px; }}
QListWidget#navigation::item {{ padding: 15px 14px; margin: 3px 10px; border-radius: 9px; }}
QListWidget#navigation::item:selected {{ background: {GREEN}; color: white; font-weight: 700; }}
QListWidget#plan-browser {{ background: transparent; border: none; outline: none; color: {INK}; }}
QListWidget#plan-browser::item {{ background: white; border: 1px solid {BORDER}; border-radius: 9px; padding: 11px 10px; margin: 2px 0; }}
QListWidget#plan-browser::item:selected {{ background: {GREEN_SOFT}; border-color: {GREEN}; color: {GREEN_DARK}; font-weight: 800; }}
QFrame.card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; }}
QLabel.section-title {{ font-size: 21px; font-weight: 750; color: {INK}; }}
QLabel.eyebrow {{ color: {GREEN}; font-size: 10px; font-weight: 800; letter-spacing: 2px; }}
QLabel.muted {{ color: {MUTED}; font-size: 12px; }}
QPushButton {{ min-height: 38px; padding: 0 16px; border-radius: 8px; border: 1px solid {BORDER}; background: white; color: {INK}; font-weight: 650; }}
QPushButton:hover {{ border-color: {GREEN}; color: {GREEN}; }}
QPushButton#primary-button {{ background: {GREEN}; color: white; border: none; }}
QPushButton#primary-button:disabled {{ background: #D7B8AD; }}
QLineEdit {{ min-height: 45px; border: 1px solid {BORDER}; border-radius: 10px; padding: 0 14px; background: white; font-size: 13px; }}
QTableWidget {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; gridline-color: #F1E8E3; selection-background-color: {GREEN_SOFT}; }}
QHeaderView::section {{ background: #F6EDE8; border: none; padding: 9px; color: {MUTED}; font-weight: 700; }}
QTextEdit {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; padding: 12px; }}
QScrollArea {{ border: none; background: transparent; }}
"""


class KpiCard(QFrame):
    def __init__(self, title: str, icon_name: str, accent: str = GREEN, priority: str = "supporting", parent=None):
        super().__init__(parent)
        self.setProperty("class", "card")
        self.setProperty("priority", priority)
        background = GREEN_SOFT if priority == "primary" else SURFACE
        self.setStyleSheet(
            f"QFrame {{background:{background};border:1px solid {BORDER};border-radius:12px;}}"
            f"QLabel#value {{color:{accent};font-size:27px;font-weight:800;border:none;background:transparent;}}"
            f"QLabel#caption {{color:{MUTED};font-size:11px;font-weight:650;border:none;background:transparent;}}"
            f"QLabel#metric-icon {{border:none;background:transparent;padding:0;}}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 14, 17, 14)
        header = QHBoxLayout()
        caption = QLabel(title)
        caption.setObjectName("caption")
        header.addWidget(caption)
        header.addStretch()
        self.icon_label = QLabel()
        self.icon_label.setObjectName("metric-icon")
        self.icon_label.setPixmap(qta.icon(icon_name, color=accent).pixmap(18, 18))
        header.addWidget(self.icon_label)
        layout.addLayout(header)
        self.value_label = QLabel("–")
        self.value_label.setObjectName("value")
        layout.addWidget(self.value_label)


class DemandRangePlot(pg.PlotWidget):
    """Decision plot combining actual records, forecast range, and capacity."""

    def __init__(self, parent=None):
        super().__init__(parent=parent, background=None)
        self.setObjectName("demand-range-plot")
        self.values = (0, 0, 0, 0)
        self.actual_values = ()
        self.setMinimumHeight(220)
        self.setMaximumHeight(240)
        self.setBackground(SURFACE)
        self.setMenuEnabled(False)
        self.setMouseEnabled(x=False, y=False)
        self.hideButtons()
        plot_item = self.getPlotItem()
        plot_item.hideAxis("left")
        plot_item.hideAxis("bottom")
        plot_item.setContentsMargins(0, 0, 0, 0)
        self.setYRange(-0.65, 0.78, padding=0)

    def set_values(self, minimum: float, point: float, maximum: float, capacity: float, actual_values=()):
        values = tuple(int(value or 0) for value in (minimum, point, maximum, capacity))
        self.values = values
        self.actual_values = tuple(int(value) for value in actual_values if value is not None)
        minimum, point, maximum, capacity = values
        self.clear()
        upper = max(100, maximum, capacity, *self.actual_values, 1)
        self.setXRange(0, upper * 1.12, padding=0)
        if maximum > 0:
            self.plot(
                [minimum, maximum],
                [0, 0],
                pen=pg.mkPen(GREEN_SOFT, width=18, capStyle=Qt.RoundCap),
            )
            self.plot(
                [minimum, maximum],
                [0, 0],
                pen=pg.mkPen(GREEN, width=3, capStyle=Qt.RoundCap),
                symbol="o",
                symbolSize=10,
                symbolBrush=pg.mkBrush(SURFACE),
                symbolPen=pg.mkPen(GREEN, width=2),
            )
            self.addItem(
                pg.ScatterPlotItem(
                    [point],
                    [0],
                    size=18,
                    brush=pg.mkBrush(GREEN_DARK),
                    pen=pg.mkPen(SURFACE, width=3),
                )
            )
            for value, label, y in (
                (minimum, f"최소 {minimum}명", -0.30),
                (point, f"기준 {point}명", 0.31),
                (maximum, f"최대 {maximum}명", -0.30),
            ):
                text = pg.TextItem(label, color=INK, anchor=(0.5, 0.5))
                text.setPos(value, y)
                self.addItem(text)
        if self.actual_values:
            actual_label = pg.TextItem("프로그램 실제 참여 기록", color=MUTED, anchor=(0, 0.5))
            actual_label.setPos(0, 0.58)
            self.addItem(actual_label)
            y_positions = [0.34 + (index % 2) * 0.10 for index in range(len(self.actual_values))]
            self.addItem(
                pg.ScatterPlotItem(
                    list(self.actual_values),
                    y_positions,
                    size=11,
                    brush=pg.mkBrush("#D99178"),
                    pen=pg.mkPen(SURFACE, width=2),
                )
            )
        if capacity > 0:
            capacity_line = pg.InfiniteLine(
                pos=capacity,
                angle=90,
                pen=pg.mkPen("#405875", width=2, style=Qt.DashLine),
                label=f"운영 정원 {capacity}명",
                labelOpts={"position": 0.91, "color": "#405875", "anchors": [(1, 1), (1, 1)]},
            )
            self.addItem(capacity_line)


class EvidenceQualityWidget(QWidget):
    """Source-to-briefing flow that avoids a misleading parts-of-whole chart."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("evidence-quality")
        self.counts = (0, 0, 0)
        self.setMinimumHeight(220)
        self.setMaximumHeight(240)

    def set_counts(self, news: int, festivals: int, analogs: int):
        self.counts = (int(news), int(festivals), int(analogs))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        width = self.width()
        source_x = 16
        source_w = max(150, int(width * 0.55))
        source_h = 47
        target_x = max(source_x + source_w + 38, int(width * 0.70))
        target_w = max(82, width - target_x - 14)
        target_y = 77
        labels = ("시장·뉴스", "공공 축제", "프로그램 실적")
        icons = ("NEWS", "EVENT", "ACTUAL")

        painter.setPen(QPen(QColor(BORDER), 1.5))
        for index in range(3):
            y = 13 + index * 62
            painter.drawLine(
                QPointF(source_x + source_w, y + source_h / 2),
                QPointF(target_x, target_y + 36),
            )

        for index, (label, icon, count) in enumerate(zip(labels, icons, self.counts)):
            y = 13 + index * 62
            painter.setPen(QPen(QColor(BORDER), 1))
            painter.setBrush(QColor(SURFACE if count else "#F5EFEB"))
            painter.drawRoundedRect(QRectF(source_x, y, source_w, source_h), 9, 9)
            painter.setPen(QColor(GREEN if count else MUTED))
            painter.setFont(QFont("", 8, QFont.Bold))
            painter.drawText(QRectF(source_x + 12, y + 7, 52, 13), Qt.AlignLeft, icon)
            painter.setPen(QColor(INK))
            painter.setFont(QFont("", 11, QFont.DemiBold))
            painter.drawText(QRectF(source_x + 12, y + 21, source_w - 62, 20), Qt.AlignLeft, label)
            painter.setPen(QColor(GREEN_DARK if count else MUTED))
            painter.setFont(QFont("", 17, QFont.Bold))
            painter.drawText(QRectF(source_x + source_w - 52, y + 8, 38, 29), Qt.AlignRight | Qt.AlignVCenter, str(count))

        painter.setPen(QPen(QColor(GREEN), 1.5))
        painter.setBrush(QColor(GREEN_SOFT))
        painter.drawRoundedRect(QRectF(target_x, target_y, target_w, 72), 12, 12)
        painter.setPen(QColor(GREEN))
        painter.setFont(QFont("", 8, QFont.Bold))
        painter.drawText(QRectF(target_x + 10, target_y + 11, target_w - 20, 14), Qt.AlignCenter, "EVIDENCE")
        painter.setPen(QColor(GREEN_DARK))
        painter.setFont(QFont("", 12, QFont.Bold))
        painter.drawText(QRectF(target_x + 8, target_y + 29, target_w - 16, 28), Qt.AlignCenter, "브리핑 근거")
        painter.setPen(QColor(MUTED))
        painter.setFont(QFont("", 9))
        total = sum(self.counts)
        painter.drawText(QRectF(target_x + 8, target_y + 51, target_w - 16, 14), Qt.AlignCenter, f"총 {total}건")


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
        nav_items = (
            ("fa5s.comments", "오케스트레이터"),
            ("fa5s.user-check", "검토·승인"),
            ("fa5s.chart-pie", "오늘의 개요"),
            ("fa5s.calendar-alt", "축제 캘린더"),
            ("fa5s.file-alt", "승인 기획서"),
        )
        for icon_name, label in nav_items:
            item = QListWidgetItem(qta.icon(icon_name, color="#E8CEC5", color_active="#FFFFFF"), label)
            self.navigation.addItem(item)
        self.navigation.setCurrentRow(0)
        self.navigation.setFixedHeight(315)
        self.navigation.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side.addWidget(self.navigation)
        side.addSpacing(8)
        self.team_role_map_path = team_role_map_path()
        self.team_role_map_pdf_path = team_role_map_pdf_path()
        self.team_role_summary = QTextBrowser()
        self.team_role_summary.setObjectName("team-role-summary")
        self.team_role_summary.setFixedHeight(126)
        self.team_role_summary.setOpenLinks(False)
        self.team_role_summary.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.team_role_summary.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.team_role_summary.setStyleSheet(
            "QTextBrowser{background:#321712;color:#F7E6E0;border:1px solid #6F352A;"
            "border-radius:11px;padding:7px;}"
        )
        self.team_role_summary.setHtml(
            "<div style='color:#E7B7A8;font-size:9px;font-weight:800;letter-spacing:1px;'>TEAM ROLE MAP</div>"
            "<table width='100%' cellspacing='0' cellpadding='3' style='color:#F7E6E0;font-size:10px;'>"
            "<tr><td width='38'><b>고아름</b></td><td>UI · 기능</td></tr>"
            "<tr><td><b>권혁</b></td><td>전체 설계 · 개발</td></tr>"
            "<tr><td><b>황길종</b></td><td>테스트 · 검증 · 템플릿 개발</td></tr>"
            "</table>"
            "<div style='margin-top:5px;padding-top:5px;border-top:1px solid #6F352A;'>"
            "<a href='team-role://open' style='color:#F2B09E;text-decoration:none;font-weight:800;'>"
            "전체 역할도 보기 ↗</a>"
            "<span style='color:#8F584B;'> · </span>"
            "<a href='team-role://pdf' style='color:#F2B09E;text-decoration:none;font-weight:800;'>"
            "PDF 다운로드 ↓</a></div>"
        )
        self.team_role_summary.anchorClicked.connect(self._open_team_role_map)
        side.addWidget(self.team_role_summary)
        side.addStretch()
        version = QLabel("Native desktop · v0.5")
        version.setObjectName("sidebar-version")
        version.setStyleSheet("color:#C99888;font-size:10px;")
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
        self.page_title = QLabel("대화형 축제 오케스트레이터")
        self.page_title.setStyleSheet(f"font-size:25px;font-weight:800;color:{INK};")
        title_box.addWidget(eyebrow)
        title_box.addWidget(self.page_title)
        top.addLayout(title_box)
        top.addStretch()
        self.refresh_button = QPushButton("새로고침")
        self.refresh_button.setIcon(qta.icon("fa5s.sync-alt", color=INK))
        self.refresh_button.clicked.connect(self.refresh_state)
        top.addWidget(self.refresh_button)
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
        self.workspace.addWidget(self._build_approval_workspace())
        self.workspace.addWidget(self._build_briefing_workspace())
        self.workspace.addWidget(self._build_calendar_workspace())
        self.workspace.addWidget(self._build_planning_workspace())
        content_layout.addWidget(self.workspace, 1)
        shell.addWidget(content, 1)
        self.navigation.currentRowChanged.connect(self._navigate)

    def _open_team_role_map(self, url=None):
        target = self.team_role_map_pdf_path if url and url.host() == "pdf" else self.team_role_map_path
        if target.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def _navigate(self, index: int):
        self.workspace.setCurrentIndex(index)
        titles = (
            "대화형 축제 오케스트레이터",
            "브리핑 검토와 담당자 승인",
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
        frame = self._card(name="agent-workflow")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(18, 13, 18, 13)
        layout.setSpacing(7)
        stages = (
            ("fa5s.crosshairs", "요청 이해", "Orchestrator"),
            ("fa5s.rss", "뉴스·행사", "Market Agent"),
            ("fa5s.chart-line", "수요예측", "Demand Agent"),
            ("fa5s.shield-alt", "제약검증", "Risk Agent"),
            ("fa5s.user-check", "담당자 승인", "Human Gate"),
        )
        self.pipeline_stages = []
        self.pipeline_icons = []
        self.pipeline_titles = []
        self.pipeline_agents = []
        for index, (icon_name, label, agent) in enumerate(stages):
            stage = QFrame()
            stage.setProperty("state", "pending")
            box = QHBoxLayout(stage)
            box.setContentsMargins(11, 9, 11, 9)
            icon = QLabel()
            icon.setPixmap(qta.icon(icon_name, color=MUTED).pixmap(18, 18))
            box.addWidget(icon)
            copy = QVBoxLayout()
            copy.setSpacing(1)
            top = QLabel(label)
            sub = QLabel(agent)
            copy.addWidget(top)
            copy.addWidget(sub)
            box.addLayout(copy)
            self.pipeline_stages.append(stage)
            self.pipeline_icons.append(icon)
            self.pipeline_titles.append(top)
            self.pipeline_agents.append(sub)
            layout.addWidget(stage, 1)
            if index < len(stages) - 1:
                connector = QLabel("•••")
                connector.setStyleSheet(f"color:{BORDER};font-size:8px;letter-spacing:1px;")
                layout.addWidget(connector)
        self._update_pipeline(False, has_briefing=False)
        return frame

    def _update_pipeline(self, approved: bool, has_briefing: bool = True):
        current_index = 5 if approved else (4 if has_briefing else 0)
        icons = ("fa5s.crosshairs", "fa5s.rss", "fa5s.chart-line", "fa5s.shield-alt", "fa5s.user-check")
        for index, stage in enumerate(self.pipeline_stages):
            if index < current_index:
                state = "complete"
                background, border, color, icon_color = GREEN_SOFT, BORDER, INK, GREEN
            elif index == current_index and current_index < 5:
                state = "current"
                background, border, color, icon_color = GREEN_DARK, GREEN_DARK, "#FFFFFF", "#F4C1AF"
            else:
                state = "pending"
                background, border, color, icon_color = "#FCF8F5", BORDER, MUTED, MUTED
            stage.setProperty("state", state)
            stage.setStyleSheet(
                f"QFrame{{background:{background};border:1px solid {border};border-radius:9px;}}"
                "QLabel{background:transparent;border:none;}"
            )
            self.pipeline_icons[index].setPixmap(qta.icon(icons[index], color=icon_color).pixmap(18, 18))
            self.pipeline_titles[index].setStyleSheet(f"color:{color};font-weight:800;font-size:11px;")
            self.pipeline_agents[index].setStyleSheet(
                f"color:{'#E8CEC5' if state == 'current' else MUTED};font-size:8px;"
            )

    def _build_orchestrator_workspace(self):
        page = QWidget()
        page.setObjectName("orchestrator-workspace")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        run_panel = QFrame()
        run_panel.setObjectName("run-briefing-panel")
        run_panel.setStyleSheet(
            f"QFrame#run-briefing-panel{{background:{GREEN_DARK};border:none;border-radius:12px;}}"
            "QLabel{background:transparent;border:none;}"
        )
        run_layout = QHBoxLayout(run_panel)
        run_layout.setContentsMargins(18, 13, 16, 13)
        run_icon = QLabel()
        run_icon.setPixmap(qta.icon("fa5s.bolt", color="#F4C1AF").pixmap(23, 23))
        run_layout.addWidget(run_icon)
        run_copy = QVBoxLayout()
        run_title = QLabel("새 브리핑 실행")
        run_title.setStyleSheet("color:white;font-size:14px;font-weight:800;")
        run_description = QLabel("뉴스·공공행사·실적을 다시 수집해 최신 판단 근거를 생성")
        run_description.setStyleSheet("color:#E8CEC5;font-size:11px;")
        run_copy.addWidget(run_title)
        run_copy.addWidget(run_description)
        run_layout.addLayout(run_copy)
        run_layout.addStretch()
        self.run_button = QPushButton("Agent 실행")
        self.run_button.setIcon(qta.icon("fa5s.play", color=GREEN_DARK))
        self.run_button.setStyleSheet(
            f"background:#FFFDFC;color:{GREEN_DARK};border:none;min-height:36px;padding:0 16px;font-weight:800;"
        )
        self.run_button.clicked.connect(self.run_morning_async)
        run_layout.addWidget(self.run_button)
        pipeline = self._build_pipeline()

        chat_card = self._card()
        chat_card.setObjectName("orchestrator-chat-card")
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
        layout.addWidget(chat_card, 1)
        controls = QHBoxLayout()
        controls.setSpacing(13)
        controls.addWidget(run_panel, 4)
        controls.addWidget(pipeline, 7)
        layout.addLayout(controls)
        return page

    def _build_approval_workspace(self):
        page = QWidget()
        page.setObjectName("approval-workspace")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        insight_card = self._card()
        insight_card.setObjectName("briefing-snapshot-card")
        insight_layout = QVBoxLayout(insight_card)
        insight_layout.setContentsMargins(22, 20, 22, 20)
        title = QLabel("브리핑 스냅샷과 승인")
        title.setProperty("class", "section-title")
        insight_layout.addWidget(title)
        approval_helper = QLabel("근거와 수요 범위를 확인한 담당자가 별도로 승인해야 기획서를 생성할 수 있습니다.")
        approval_helper.setWordWrap(True)
        approval_helper.setProperty("class", "muted")
        insight_layout.addWidget(approval_helper)
        self.snapshot_title = QLabel("브리핑 없음")
        self.snapshot_title.setWordWrap(True)
        self.snapshot_title.setStyleSheet(f"font-size:17px;font-weight:800;color:{INK};")
        insight_layout.addWidget(self.snapshot_title)
        self.snapshot_summary = QLabel("브리핑을 실행하면 핵심 지표와 수요 범위가 표시됩니다.")
        self.snapshot_summary.setWordWrap(True)
        self.snapshot_summary.setProperty("class", "muted")
        insight_layout.addWidget(self.snapshot_summary)
        self.orchestrator_chart = QChartView(self._new_demand_chart(compact=True))
        self.orchestrator_chart.setRenderHint(QPainter.Antialiasing)
        self.orchestrator_chart.setMinimumHeight(280)
        insight_layout.addWidget(self.orchestrator_chart, 1)
        self.approval_status = QLabel("검토 대기")
        self.approval_status.setWordWrap(True)
        self.approval_status.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN};padding:10px 13px;border-radius:8px;font-weight:750;"
        )
        insight_layout.addWidget(self.approval_status)
        actions = QHBoxLayout()
        self.approve_button = QPushButton("현재 브리핑 승인")
        self.approve_button.clicked.connect(self.approve_current)
        self.create_plan_button = QPushButton("승인 근거로 기획서 생성")
        self.create_plan_button.setObjectName("primary-button")
        self.create_plan_button.clicked.connect(self.create_plan)
        actions.addWidget(self.approve_button)
        actions.addWidget(self.create_plan_button)
        insight_layout.addLayout(actions)
        layout.addWidget(insight_card, 1)
        return page

    def _build_briefing_workspace(self):
        page = QWidget()
        page.setObjectName("briefing-workspace")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        context_band = QFrame()
        context_band.setObjectName("briefing-context-band")
        context_band.setStyleSheet(
            f"QFrame#briefing-context-band{{background:#F7EEE8;border:1px solid {BORDER};border-radius:10px;}}"
            "QLabel{background:transparent;border:none;}"
        )
        context_layout = QHBoxLayout(context_band)
        context_layout.setContentsMargins(16, 10, 16, 10)
        context_icon = QLabel()
        context_icon.setPixmap(qta.icon("fa5s.satellite-dish", color=GREEN).pixmap(20, 20))
        context_layout.addWidget(context_icon)
        context_copy = QVBoxLayout()
        self.briefing_context_title = QLabel("브리핑 없음")
        self.briefing_context_title.setStyleSheet(f"color:{INK};font-size:13px;font-weight:800;")
        self.briefing_context_meta = QLabel("새 브리핑을 실행하면 수집 기준과 상태가 표시됩니다.")
        self.briefing_context_meta.setStyleSheet(f"color:{MUTED};font-size:10px;")
        context_copy.addWidget(self.briefing_context_title)
        context_copy.addWidget(self.briefing_context_meta)
        context_layout.addLayout(context_copy)
        context_layout.addStretch()
        self.briefing_context_status = QLabel("대기")
        self.briefing_context_status.setStyleSheet(
            f"background:{SURFACE};color:{MUTED};border:1px solid {BORDER};padding:6px 10px;border-radius:8px;font-weight:800;"
        )
        context_layout.addWidget(self.briefing_context_status)
        layout.addWidget(context_band)
        kpis = QHBoxLayout()
        self.kpi_news = KpiCard("수집 뉴스", "fa5s.newspaper")
        self.kpi_festivals = KpiCard("유사 축제·행사", "fa5s.map-marked-alt")
        self.kpi_demand = KpiCard(
            "예상 프로그램 참여",
            "fa5s.people-arrows",
            AMBER,
            priority="primary",
        )
        self.kpi_capacity = KpiCard("승인 운영 정원", "fa5s.user-check", "#405875")
        kpis.addWidget(self.kpi_demand, 2)
        for card in (self.kpi_capacity, self.kpi_festivals, self.kpi_news):
            kpis.addWidget(card, 1)
        layout.addLayout(kpis)

        decision_brief = self._card(name="decision-brief")
        decision_layout = QHBoxLayout(decision_brief)
        decision_layout.setContentsMargins(18, 12, 18, 12)
        decision_layout.setSpacing(0)

        def add_decision_cell(icon_name, title, value_attr, detail_attr):
            cell = QWidget()
            cell_layout = QHBoxLayout(cell)
            cell_layout.setContentsMargins(10, 2, 18, 2)
            icon = QLabel()
            icon.setPixmap(qta.icon(icon_name, color=GREEN).pixmap(20, 20))
            cell_layout.addWidget(icon)
            copy = QVBoxLayout()
            copy.setSpacing(1)
            title_label = QLabel(title)
            title_label.setStyleSheet(f"color:{MUTED};font-size:9px;font-weight:800;")
            value_label = QLabel("정보 없음")
            value_label.setStyleSheet(f"color:{INK};font-size:14px;font-weight:800;")
            detail_label = QLabel("브리핑 데이터 필요")
            detail_label.setStyleSheet(f"color:{MUTED};font-size:10px;")
            copy.addWidget(title_label)
            copy.addWidget(value_label)
            copy.addWidget(detail_label)
            cell_layout.addLayout(copy, 1)
            setattr(self, value_attr, value_label)
            setattr(self, detail_attr, detail_label)
            decision_layout.addWidget(cell, 1)

        add_decision_cell("fa5s.traffic-light", "운영 판단", "demand_decision_label", "demand_decision_detail")
        add_decision_cell("fa5s.users-cog", "회차 운영", "operation_scale_value", "operation_scale_detail")
        add_decision_cell("fa5s.project-diagram", "근거 준비", "evidence_readiness_value", "evidence_readiness_detail")
        layout.addWidget(decision_brief)

        charts = QHBoxLayout()
        demand_card = self._card()
        demand_card.setMaximumHeight(315)
        demand_layout = QVBoxLayout(demand_card)
        title = QLabel("수요예측 범위와 운영 정원")
        title.setProperty("class", "section-title")
        demand_layout.addWidget(title)
        subtitle = QLabel("실제 참여 기록의 분포, 예측 범위, 기준점과 승인 정원을 한 축에서 비교")
        subtitle.setProperty("class", "muted")
        demand_layout.addWidget(subtitle)
        self.demand_chart_status = QLabel("프로그램 실적을 불러오면 운영 판단이 표시됩니다")
        self.demand_chart_status.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN_DARK};padding:6px 9px;border-radius:7px;font-size:10px;font-weight:800;"
        )
        demand_layout.addWidget(self.demand_chart_status)
        self.demand_visual = DemandRangePlot()
        demand_layout.addWidget(self.demand_visual)
        charts.addWidget(demand_card, 3)

        evidence_card = self._card()
        evidence_card.setMaximumHeight(315)
        evidence_layout = QVBoxLayout(evidence_card)
        title = QLabel("근거 수집 흐름")
        title.setProperty("class", "section-title")
        evidence_layout.addWidget(title)
        subtitle = QLabel("서로 다른 원천을 비율로 왜곡하지 않고 브리핑까지의 연결로 표시")
        subtitle.setWordWrap(True)
        subtitle.setProperty("class", "muted")
        evidence_layout.addWidget(subtitle)
        self.evidence_visual = EvidenceQualityWidget()
        evidence_layout.addWidget(self.evidence_visual)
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
            f"background:#FCF7F4;color:{INK};padding:12px;border-radius:8px;font-size:12px;"
        )
        detail_layout.addWidget(self.calendar_detail_description)
        related_label = QLabel("관련 기사")
        related_label.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:800;")
        detail_layout.addWidget(related_label)
        self.calendar_related_articles = QTextBrowser()
        self.calendar_related_articles.setObjectName("calendar-related-articles")
        self.calendar_related_articles.setOpenExternalLinks(True)
        self.calendar_related_articles.setMinimumHeight(150)
        self.calendar_related_articles.setStyleSheet(
            f"background:#FCF7F4;color:{INK};border:1px solid {BORDER};border-radius:8px;padding:8px;"
        )
        self.calendar_news = []
        self._render_calendar_articles([])
        detail_layout.addWidget(self.calendar_related_articles, 1)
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
        self._render_calendar_articles(self._related_news_for_festival(festival))

    def _related_news_for_festival(self, festival, limit=5):
        festival_name = str(festival.get("name") or "").strip().lower()
        normalized_name = re.sub(r"[^가-힣a-z0-9]", "", festival_name)
        name_core = re.sub(r"(?:축제|페스티벌|문화제|행사|체험주간)$", "", normalized_name)
        strong_terms = {name_core} if len(name_core) >= 3 else set()
        administrative_prefixes = (
            "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
            "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주",
        )
        for prefix in administrative_prefixes:
            if name_core.startswith(prefix) and len(name_core) - len(prefix) >= 3:
                strong_terms.add(name_core[len(prefix):])
        for token in re.findall(r"[가-힣A-Za-z0-9]{3,}", festival_name):
            token = re.sub(r"(?:축제|페스티벌|문화제|행사)$", "", token.lower())
            if len(token) >= 3 and token not in {"지역", "문화", "체험", "주간"}:
                strong_terms.add(token)
        festival_id = str(festival.get("id") or festival.get("festival_id") or "").strip().lower()
        ranked = []
        for index, article in enumerate(getattr(self, "calendar_news", [])):
            article_text = " ".join(
                str(article.get(key) or "")
                for key in ("title", "summary", "description")
            ).lower()
            normalized_article = re.sub(r"[^가-힣a-z0-9]", "", article_text)
            explicit_names = article.get("related_festivals") or []
            if isinstance(explicit_names, str):
                explicit_names = [explicit_names]
            explicit_ids = article.get("related_festival_ids") or []
            if isinstance(explicit_ids, (str, int)):
                explicit_ids = [explicit_ids]
            explicit = (
                festival_name in {str(name).strip().lower() for name in explicit_names}
                or (festival_id and festival_id in {str(value).strip().lower() for value in explicit_ids})
            )
            direct_name_match = len(normalized_name) >= 3 and normalized_name in normalized_article
            term_matches = sum(1 for term in strong_terms if term in normalized_article)
            score = 100 if explicit else 50 if direct_name_match else term_matches
            if score:
                ranked.append((score, -index, article))
        ranked.sort(reverse=True, key=lambda item: (item[0], item[1]))
        return [article for _, _, article in ranked[:limit]]

    def _render_calendar_articles(self, articles):
        if not articles:
            self.calendar_related_articles.setHtml(
                f'<p style="color:{MUTED};">선택한 축제와 연결된 수집 기사가 없습니다.</p>'
            )
            return
        rows = []
        for article in articles:
            title = escape(str(article.get("title") or "제목 없는 기사"))
            source = escape(str(article.get("source") or "출처 정보 없음"))
            link = str(article.get("link") or "")
            if link.startswith(("https://", "http://")):
                headline = f'<a href="{escape(link)}" style="color:{GREEN};font-weight:800;">{title}</a>'
            else:
                headline = f'<b>{title}</b>'
            rows.append(f'<p style="margin:0 0 10px 0;">{headline}<br><span style="color:{MUTED};font-size:10px;">{source}</span></p>')
        self.calendar_related_articles.setHtml("".join(rows))

    def _reset_calendar_detail(self):
        self.calendar_detail_title.setText("축제를 선택해 주세요")
        self.calendar_detail_period.setText("기간\n정보 없음")
        self.calendar_detail_location.setText("위치·장소\n정보 없음")
        self.calendar_detail_scale.setText("행사 규모\n정보 없음")
        self.calendar_detail_organizer.setText("주최기관\n정보 없음")
        self.calendar_detail_description.setText("정보 없음")
        self._render_calendar_articles([])

    def _build_planning_workspace(self):
        page = QWidget()
        page.setObjectName("planning-workspace")
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        browser = self._card()
        browser_layout = QVBoxLayout(browser)
        browser_layout.setContentsMargins(18, 18, 18, 18)
        heading = QLabel("승인 문서함")
        heading.setProperty("class", "section-title")
        browser_layout.addWidget(heading)
        self.plan_gate_status = QLabel("브리핑 검토 대기")
        self.plan_gate_status.setWordWrap(True)
        self.plan_gate_status.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN_DARK};padding:12px;border-radius:9px;font-weight:800;"
        )
        browser_layout.addWidget(self.plan_gate_status)
        browser_note = QLabel("승인된 문서는 동일한 표준 양식과 최초 승인 이력을 유지합니다.")
        browser_note.setWordWrap(True)
        browser_note.setProperty("class", "muted")
        browser_layout.addWidget(browser_note)
        self.plan_list = QListWidget()
        self.plan_list.setObjectName("plan-browser")
        self.plan_list.setSpacing(4)
        self.plan_list.setWordWrap(True)
        self.plan_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.plan_list.currentRowChanged.connect(self._select_plan)
        browser_layout.addWidget(self.plan_list, 1)
        layout.addWidget(browser, 2)

        plan_card = self._card()
        plan_layout = QVBoxLayout(plan_card)
        plan_layout.setContentsMargins(20, 20, 20, 20)
        document_header = QHBoxLayout()
        document_copy = QVBoxLayout()
        heading = QLabel("4Sight 표준 축제기획서")
        heading.setProperty("class", "section-title")
        document_copy.addWidget(heading)
        subtitle = QLabel("문서통제 · 근거 · 수요 · 운영 · 예산 · 위험 · 성과 · 승인")
        subtitle.setProperty("class", "muted")
        document_copy.addWidget(subtitle)
        document_header.addLayout(document_copy, 1)
        version_badge = QLabel("STANDARD v1.0")
        version_badge.setStyleSheet(
            f"background:{GREEN_DARK};color:white;border-radius:8px;padding:8px 11px;font-size:9px;font-weight:800;"
        )
        document_header.addWidget(version_badge)
        plan_layout.addLayout(document_header)
        self.plan_text = QTextBrowser()
        self.plan_text.setOpenExternalLinks(True)
        self.plan_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.plan_text.setPlaceholderText("승인된 표준 기획서가 여기에 표시됩니다.")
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
            label.setStyleSheet(f"background:#F7EEEA;color:{INK};padding:11px 14px;border-radius:11px;font-size:12px;")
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

    def _append_persona_answers(self, personas):
        panel = QWidget()
        panel.setObjectName("persona-analysis-grid")
        grid = QGridLayout(panel)
        grid.setContentsMargins(0, 3, 0, 3)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for index, persona in enumerate(personas):
            card = QFrame()
            card.setObjectName(f"persona-{persona['id']}")
            card.setStyleSheet(
                "QFrame{background:#FFFDFC;border:1px solid #E7D2CA;border-radius:12px;}"
                "QLabel{border:none;background:transparent;}"
            )
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(13, 12, 13, 13)
            card_layout.setSpacing(5)
            header = QHBoxLayout()
            icon = QLabel()
            icon.setPixmap(qta.icon(persona["icon"], color="white").pixmap(19, 19))
            icon.setFixedSize(34, 34)
            icon.setAlignment(Qt.AlignCenter)
            icon.setStyleSheet(f"background:{persona['accent']};border-radius:9px;")
            title = QLabel(f"{persona['title']} · {persona['english']}")
            title.setStyleSheet(f"font-size:13px;font-weight:800;color:{INK};")
            header.addWidget(icon)
            header.addWidget(title, 1)
            card_layout.addLayout(header)
            focus = QLabel(persona["focus"])
            focus.setWordWrap(True)
            focus.setStyleSheet(f"font-size:10px;font-weight:700;color:{persona['accent']};")
            card_layout.addWidget(focus)
            answer = QLabel(persona["answer"])
            answer.setWordWrap(True)
            answer.setStyleSheet(f"font-size:11px;line-height:1.45;color:{MUTED};")
            card_layout.addWidget(answer)
            grid.addWidget(card, index // 2, index % 2)
        self.chat_messages.addWidget(panel)
        return panel

    def submit_chat(self):
        message = self.chat_input.text().strip()
        if not message:
            return
        self._append_message("user", message)
        self.chat_input.clear()
        try:
            response = self.runtime.controller.chat({"message": message})
            self._append_message("agent", response.get("message", "요청을 처리했습니다."))
            if response.get("personas"):
                self._append_persona_answers(response["personas"])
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
        self.briefing_context_title.setText(f"브리핑 #{briefing['id']} · {briefing['title']}")
        mode_label = "시연용 번들 데이터" if is_demo else "수집 데이터"
        collected_at = briefing.get("created_at") or payload.get("collected_at") or "기준 시각 정보 없음"
        self.briefing_context_meta.setText(f"{mode_label} · {collected_at}")
        self.briefing_context_status.setText("승인 완료" if briefing.get("status") == "approved" else "검토 대기")
        self.snapshot_title.setText(f"#{briefing['id']} · {briefing['title']}")
        self.snapshot_summary.setText(briefing["summary"])
        analogs = payload.get("analogs", [])
        usable_analogs = usable_program_analogs(analogs)
        actual_values = [item["program_attendance"] for item in usable_analogs]
        values = [demand_range[0], point, demand_range[1], capacity]
        self.demand_visual.set_values(*values, actual_values=actual_values)
        self._set_demand_series(self.snapshot_demand_series, values)
        self.evidence_visual.set_counts(len(news), len(festivals), len(usable_analogs))
        request = payload.get("request", {})
        sessions = int(request.get("sessions") or 0)
        per_session = int(request.get("capacity_per_session") or 0)
        if forecast.get("status") == "estimated":
            if capacity and demand_range[1] >= capacity:
                self.demand_decision_label.setText("정원 상단 도달")
                self.demand_decision_detail.setText("예약 상한·현장 대기 통제 필요")
                self.demand_chart_status.setText(f"운영 판단 · 예측 상단 {demand_range[1]}명 / 정원 {capacity}명 · 추가 예약 통제")
            else:
                self.demand_decision_label.setText("정원 내 운영 가능")
                self.demand_decision_detail.setText(f"예측 상단 {demand_range[1]}명 · 정원 {capacity}명")
                self.demand_chart_status.setText(f"운영 판단 · 예측 범위 {demand_range[0]}–{demand_range[1]}명 / 정원 {capacity}명")
        else:
            self.demand_decision_label.setText("수요 산정 보류")
            self.demand_decision_detail.setText("프로그램 실제 참여 기록 필요")
            self.demand_chart_status.setText("수요 판단 보류 · 프로그램 실제 참여 기록을 확보하세요")
        self.operation_scale_value.setText(f"{per_session}명 × {sessions}회" if per_session and sessions else "운영 규모 미정")
        self.operation_scale_detail.setText(f"승인 정원 {capacity}명" if capacity else "정원 설정 필요")
        self.evidence_readiness_value.setText(f"실제 참여 {len(usable_analogs)}건")
        self.evidence_readiness_detail.setText(f"뉴스 {len(news)} · 공공행사 {len(festivals)}")
        self._populate_news(news)
        self._populate_festivals(festivals)
        self.calendar_news = list(news)
        self.calendar_widget.set_festivals(festivals)
        if festivals:
            self._show_calendar_detail(festivals[0])
        else:
            self._reset_calendar_detail()
        approved = briefing.get("status") == "approved"
        self._update_pipeline(approved, has_briefing=True)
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
        self._populate_plans(plans)

    def _clear_state(self):
        for card in (self.kpi_news, self.kpi_festivals, self.kpi_demand, self.kpi_capacity):
            card.value_label.setText("–")
        self.demand_visual.set_values(0, 0, 0, 0)
        self.evidence_visual.set_counts(0, 0, 0)
        self.demand_decision_label.setText("정보 없음")
        self.demand_decision_detail.setText("브리핑 데이터 필요")
        self.operation_scale_value.setText("정보 없음")
        self.operation_scale_detail.setText("브리핑 데이터 필요")
        self.evidence_readiness_value.setText("정보 없음")
        self.evidence_readiness_detail.setText("브리핑 데이터 필요")
        self.demand_chart_status.setText("프로그램 실적을 불러오면 운영 판단이 표시됩니다")
        self.briefing_context_title.setText("브리핑 없음")
        self.briefing_context_meta.setText("새 브리핑을 실행하면 수집 기준과 상태가 표시됩니다.")
        self.briefing_context_status.setText("대기")
        self._update_pipeline(False, has_briefing=False)
        self.approve_button.setEnabled(False)
        self.create_plan_button.setEnabled(False)
        self.calendar_news = []
        self.calendar_widget.set_festivals([])
        self._reset_calendar_detail()
        self.data_mode_badge.hide()
        self._populate_plans([])

    def _populate_plans(self, plans):
        selected = None
        current_item = self.plan_list.currentItem()
        if current_item:
            selected = current_item.data(Qt.UserRole)
        self.plan_rows = {plan["id"]: plan for plan in plans}
        self.plan_list.blockSignals(True)
        self.plan_list.clear()
        selected_row = 0
        for row, plan in enumerate(plans):
            display_title = plan.get("title", "표준 축제기획서")
            display_title = display_title.replace("[시연용] 4Sight 표준 축제기획서 · ", "[시연용] ")
            display_title = display_title.replace("4Sight 표준 축제기획서 · ", "")
            item = QListWidgetItem(
                f"{display_title}\n"
                f"브리핑 #{plan.get('briefing_id')} · {plan.get('created_at', '')}"
            )
            item.setData(Qt.UserRole, plan["id"])
            self.plan_list.addItem(item)
            if plan["id"] == selected:
                selected_row = row
        self.plan_list.blockSignals(False)
        if plans:
            self.plan_list.setCurrentRow(selected_row)
            self._select_plan(selected_row)
        else:
            self.plan_text.clear()

    def _render_plan_report_html(self, plan):
        content = plan.get("content", "")

        def field(label, fallback="미정"):
            match = re.search(rf"\|\s*{re.escape(label)}\s*\|\s*([^|\n]+)", content)
            return escape(match.group(1).strip()) if match else fallback

        markdown = QTextDocument()
        markdown.setDefaultStyleSheet(
            f"body {{ color:{INK}; font-size:12px; line-height:1.55; }} "
            f"h1 {{ color:{GREEN_DARK}; font-size:26px; margin-top:28px; }} "
            f"h2 {{ color:{GREEN_DARK}; font-size:20px; margin-top:26px; border-bottom:1px solid {BORDER}; padding-bottom:6px; }} "
            f"h3 {{ color:{GREEN}; font-size:15px; margin-top:20px; }} "
            f"table {{ border-collapse:collapse; margin:8px 0 18px 0; }} "
            f"th {{ background:{GREEN_DARK}; color:white; padding:8px; }} "
            f"td {{ border:1px solid {BORDER}; padding:8px; vertical-align:top; }} "
            f"blockquote {{ background:{GREEN_SOFT}; color:{GREEN_DARK}; padding:10px; border-left:4px solid {GREEN}; }}"
        )
        markdown.setMarkdown(content)
        report_html = markdown.toHtml()
        title_text = plan.get("title", "")
        if "겨울" in title_text or "야간" in title_text or "빛" in title_text:
            hero_asset = REPORT_IMAGES[1]
        else:
            hero_asset = REPORT_IMAGES[2]
        images = []
        for asset in REPORT_IMAGES:
            image_uri = report_asset_path(asset["filename"]).resolve().as_uri()
            images.append(
                f'<td width="33%" style="padding:4px;">'
                f'<img src="{image_uri}" height="90"><br>'
                f'<b>{escape(asset["label"])}</b><br>'
                f'<span style="color:{MUTED};font-size:9px;">{escape(asset["reference"])}<br>'
                f'Photo · {escape(asset["photographer"])} · {escape(asset["license"])}<br>'
                f'<a href="{escape(asset["source"])}">Wikimedia Commons 원본</a></span></td>'
            )
        cover = f"""
        <table width="100%" cellspacing="0" cellpadding="0" style="background:{GREEN_DARK};color:white;">
          <tr><td style="padding:22px 24px;">
            <span style="font-size:10px;letter-spacing:2px;color:#E8B5A5;">4SIGHT APPROVED PLANNING REPORT</span><br>
            <span style="font-size:27px;font-weight:700;">{escape(plan.get('title', '4Sight 표준 축제기획서'))}</span><br><br>
            <span style="font-size:11px;color:#F3D9D1;">문서번호 {field('문서번호')} · 승인자 {field('승인자')} · {field('승인 시각')}</span>
          </td></tr>
        </table>
        <p style="margin:0;"><img src="{report_asset_path(hero_asset['filename']).resolve().as_uri()}" width="500"></p>
        <table width="100%" cellspacing="0" cellpadding="10" style="background:{GREEN_SOFT};">
          <tr>
            <td width="33%"><span style="color:{MUTED};font-size:9px;">대상 지역</span><br><b>{field('대상 지역')}</b></td>
            <td width="34%"><span style="color:{MUTED};font-size:9px;">기획 주제</span><br><b>{field('기획 주제')}</b></td>
            <td width="33%"><span style="color:{MUTED};font-size:9px;">승인 예산 상한</span><br><b>{field('승인 예산 상한')}</b></td>
          </tr>
        </table>
        <h2 style="color:{GREEN_DARK};margin-top:24px;">REPORT CONTENTS</h2>
        <table width="100%" cellspacing="0" cellpadding="8" style="background:#FBF6F1;">
          <tr><td width="25%"><b>00–03</b><br>컨셉·역할·근거·수요</td><td width="25%"><b>04–06</b><br>프로그램·운영·예산</td><td width="25%"><b>07–09</b><br>위험·성과·승인</td><td width="25%"><b>APPENDIX</b><br>사진·출처</td></tr>
        </table>
        <h2 style="color:{GREEN_DARK};margin-top:24px;">ACTUAL FESTIVAL BENCHMARKS</h2>
        <p style="color:{AMBER};font-weight:700;">실제 축제 현장 사진입니다. 단, 현재 기획 대상 행사의 사진은 아닙니다.</p>
        <table width="100%" cellspacing="2" cellpadding="0"><tr>{''.join(images)}</tr></table>
        <p style="color:{MUTED};font-size:9px;">Wikimedia Commons · 사진별 작가·라이선스·원본 링크는 문서 부록 및 Third-Party Notices에 기록했습니다.</p>
        <hr>
        """
        return re.sub(r"(<body[^>]*>)", rf"\1{cover}", report_html, count=1)

    def _select_plan(self, row):
        item = self.plan_list.item(row)
        if not item:
            return
        plan = getattr(self, "plan_rows", {}).get(item.data(Qt.UserRole))
        if plan:
            self.plan_text.setHtml(self._render_plan_report_html(plan))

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
        self.navigation.setCurrentRow(4)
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
        self.run_button.setText("Agent 실행")
        self.refresh_state()
        self._append_message("agent", result.get("summary", "새 브리핑을 생성했습니다."))

    def _morning_failed(self, message: str):
        self.run_button.setEnabled(True)
        self.run_button.setText("Agent 실행")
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
