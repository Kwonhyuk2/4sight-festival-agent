import os
import re
import sys
from html import escape
from typing import Any, Dict, Optional

import qtawesome as qta
import pyqtgraph as pg
from PySide6.QtCore import QObject, QPointF, QRunnable, QRectF, Qt, QThreadPool, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QTextDocument
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QButtonGroup,
    QFrame,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QCheckBox,
    QRadioButton,
    QSizePolicy,
    QTabBar,
    QScrollArea,
    QStackedWidget,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .app import Runtime
from .condition_controls import ConditionChoice, ConditionDate
from .desktop_calendar import FestivalCalendarWidget, festival_date_range, festival_display_name, festival_location_label
from .desktop_theme import ACCENT as GREEN, NAVY as GREEN_DARK, SOFT as GREEN_SOFT
from .desktop_theme import BORDER, CANVAS, FOCUS, INK, MUTED, ON_NAVY_MUTED, ON_NAVY_TEXT, SURFACE
from .forecast import usable_program_analogs
from .paths import get_data_dir, package_root, team_role_map_path, team_role_map_pdf_path
from .personas import default_persona_definitions
from .recommendations import rank_festival_recommendations
from .service import ambiguous_festival_names, missing_collection_evidence
from .user_preferences import USER_PREFERENCE_QUESTIONS
from .report_assets import REPORT_IMAGES, festival_reference_photo, report_asset_path

AMBER = "#846020"
BRAND_DIR = package_root() / "resources" / "brand"

PRESENTATION_WBS = (
    ("M1 대상 사용자·핵심 이용 흐름 정의", "고아름", "6일", 0, 0),
    ("M1 화면 목적·데이터 필드·상태 전이 정의", "고아름", "약 2주 · 13일", 0, 1),
    ("M3 정보 위계·좌측 메뉴·화면 이동 설계", "고아름", "약 2주 · 13일", 0, 1),
    ("M3 오케스트레이터 대화 UI·입력 폼 구현", "고아름", "2주 · 14일", 1, 2),
    ("M4 검토·승인 복수선택 UI 구현", "고아름", "2주 · 14일", 1, 2),
    ("M4 캘린더·기사·공문·공지 연결 UI", "고아름", "1주 · 7일", 2, 2),
    ("M4 승인 기획서 조회·문서함 UI 구현", "고아름", "약 2주 · 13일", 2, 3),
    ("M3 사용자·페르소나 설정 UI 구현", "고아름", "약 2주 · 13일", 2, 3),
    ("M3 입력·선택·조회·상태 표시 상호작용 구현", "고아름", "1주 · 7일", 3, 3),
    ("M3 오류·빈 값·최소 화면 상태 구현", "고아름", "약 2주 · 12일", 3, 4),
    ("M3 접근성·해상도·가독성 점검", "고아름", "약 2주 · 12일", 3, 4),
    ("M6 디자인 일관성·최종 화면 캡처", "고아름", "5일", 4, 4),
    ("M5 테스트 결함 UI 수정·재현 확인", "고아름", "약 2주 · 12일", 3, 4),
    ("M6 보고서 UI·패키지 화면 최종 확인", "고아름", "5일", 4, 4),
    ("M6 기능 흐름·사용성 개선안 문서화", "고아름", "5일", 4, 4),
    ("최종 데모 동선·슬라이드·리허설", "고아름", "6일", 4, 5),
    ("M6 릴리스 공동 승인·UI 사용 흐름 확인", "고아름", "1일", 5, 5),
    ("M1 제품 목표·범위·개발 우선순위 확정", "권혁", "6일", 0, 0),
    ("M1 아키텍처·모듈·서비스 경계 설계", "권혁", "약 2주 · 13일", 0, 1),
    ("M1 데이터 모델·데이터베이스 설계", "권혁", "약 2주 · 13일", 0, 1),
    ("M1 보안·승인 원칙·연결 규칙 확정", "권혁", "6일", 0, 0),
    ("M2 뉴스·축제 데이터·API 어댑터", "권혁", "2주 · 14일", 1, 2),
    ("M2 수요 범위·근거 추적 데이터 처리", "권혁", "2주 · 14일", 1, 2),
    ("M2 오케스트레이터 파이프라인 개발", "권혁", "2주 · 14일", 1, 2),
    ("M2 전문 에이전트 파이프라인 개발", "권혁", "2주 · 14일", 1, 2),
    ("M4 승인 게이트·승인 전 생성 차단", "권혁", "2주 · 14일", 1, 2),
    ("M4 기획서 생성·조회·결과 재현 로직", "권혁", "약 2주 · 13일", 2, 3),
    ("M1 보안·API·데이터 정합성 처리", "권혁", "1주 · 7일", 3, 3),
    ("M3 화면 연동·예외 처리·통합 개발", "권혁", "1주 · 7일", 3, 3),
    ("M5 테스트 결함 백엔드 수정·회귀 지원", "권혁", "약 2주 · 12일", 3, 4),
    ("M6 기획서 템플릿·승인 이력·출처 데이터 연동", "권혁", "1주 · 7일", 3, 3),
    ("M6 CI·패키징·운영체제별 설치 가이드", "권혁", "약 2주 · 12일", 3, 4),
    ("M6 기술 의사결정·릴리스 변경 기록", "권혁", "5일", 4, 4),
    ("M6 코드 동결·배포·백업·릴리스 기록·기술 Q&A", "권혁", "6일", 4, 5),
    ("M1 아키텍처·승인·보안 원칙 검토", "황길종", "6일", 0, 0),
    ("M5 완료 조건·근거·누락값 검증 기준 수립", "황길종", "6일", 0, 0),
    ("M5 단위 테스트 케이스·테스트 데이터 구축", "황길종", "약 2주 · 13일", 0, 1),
    ("M5 통합 테스트·서비스 계층 추적 검증", "황길종", "2주 · 14일", 1, 2),
    ("M5 사용자 시나리오·회귀 테스트 설계", "황길종", "2주 · 14일", 1, 2),
    ("M5 정상·오류·빈 값·최소 화면 검증", "황길종", "2주 · 14일", 1, 2),
    ("M5 승인 차단·승인 후 결과 재현 검증", "황길종", "2주 · 14일", 1, 2),
    ("M5 근거 링크·기사 연결·데이터 정합성 검증", "황길종", "1주 · 7일", 2, 2),
    ("M2 뉴스·축제 데이터·에이전트 결과 검증", "황길종", "약 2주 · 13일", 2, 3),
    ("M5 결함 재현 절차·기대 결과·증거 화면 기록", "황길종", "1주 · 7일", 3, 3),
    ("M6 축제 기획서 템플릿 개발", "황길종", "1주 · 7일", 3, 3),
    ("M6 검토 기록·검증 보고서 템플릿 개발", "황길종", "1주 · 7일", 3, 3),
    ("M6 Windows 실행파일 검증", "황길종", "5일", 4, 4),
    ("M6 macOS 실행파일 검증", "황길종", "5일", 4, 4),
    ("M6 Linux 실행파일 검증", "황길종", "5일", 4, 4),
    ("M5 독립 회귀·사용자 인수 테스트", "황길종", "약 2주 · 12일", 3, 4),
    ("M6 릴리스 공동 승인·최종 제출물 품질 확인", "황길종", "6일", 4, 5),
)

APP_STYLE = f"""
QMainWindow, QWidget#app-root {{ background: {CANVAS}; color: {INK}; }}
QFrame#top-navigation {{ background: #101C36; border: none; }}

QTabBar#navigation::tab {{ background: transparent; color: {ON_NAVY_TEXT}; padding: 0 14px; min-height: 46px; border-bottom: 3px solid transparent; font-size: 14px; font-weight: 750; }}
QTabBar#navigation::tab:hover {{ background: #283855; }}
QTabBar#navigation::tab:selected {{ border-bottom-color: #FFA88F; color: white; }}
QListWidget#plan-browser {{ background: transparent; border: none; outline: none; color: {INK}; }}
QListWidget#plan-browser::item {{ background: white; border: 1px solid {BORDER}; border-radius: 9px; padding: 11px 10px; margin: 2px 0; }}
QListWidget#plan-browser::item:selected {{ background: {GREEN_SOFT}; border-color: {GREEN}; color: {GREEN_DARK}; font-weight: 800; }}
QFrame.card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel.section-title {{ font-size: 21px; font-weight: 750; color: {INK}; }}
QLabel.eyebrow {{ color: {GREEN}; font-size: 10px; font-weight: 800; letter-spacing: 2px; }}
QLabel.muted {{ color: {MUTED}; font-size: 12px; }}
QPushButton {{ min-height: 38px; padding: 0 16px; border-radius: 8px; border: 1px solid {BORDER}; background: white; color: {INK}; font-weight: 650; }}
QPushButton:hover {{ border-color: {GREEN}; color: {GREEN}; }}
QPushButton#primary-button {{ background: {GREEN}; color: white; border: none; }}
QPushButton#primary-button:disabled {{ background: {BORDER}; color: {MUTED}; }}
QLineEdit {{ min-height: 45px; border: 1px solid {BORDER}; border-radius: 10px; padding: 0 14px; background: white; font-size: 13px; }}
QTableWidget {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; gridline-color: {BORDER}; selection-background-color: {GREEN_SOFT}; }}
QHeaderView::section {{ background: {CANVAS}; border: none; padding: 9px; color: {MUTED}; font-weight: 700; }}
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


class PipelineConnector(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("pipeline-connector")
        self.setFixedSize(22, 14)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(MUTED), 1.4, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(1, 7), QPointF(19, 7))
        painter.setPen(QPen(QColor(MUTED), 1.4))
        painter.drawLine(QPointF(16, 4), QPointF(20, 7))
        painter.drawLine(QPointF(20, 7), QPointF(16, 10))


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
                    brush=pg.mkBrush("#7098C6"),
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
            painter.setBrush(QColor(SURFACE if count else CANVAS))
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


class LeftTabWidget(QWidget):
    """Compact real tabs pinned to the left on every platform."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        tab_row = QHBoxLayout()
        tab_row.setContentsMargins(0, 0, 0, 0)
        self._tab_bar = QTabBar()
        self._tab_bar.setObjectName("master-data-tab-bar")
        self._tab_bar.setExpanding(False)
        self._tab_bar.setDrawBase(False)
        self._tab_bar.setUsesScrollButtons(False)
        tab_row.addWidget(self._tab_bar, 0, Qt.AlignmentFlag.AlignLeft)
        tab_row.addStretch(1)
        layout.addLayout(tab_row)
        self._stack = QStackedWidget()
        self._stack.setObjectName("master-data-tab-content")
        layout.addWidget(self._stack, 1)
        self._tab_bar.currentChanged.connect(self._stack.setCurrentIndex)

    def addTab(self, widget, label):
        index = self._stack.addWidget(widget)
        self._tab_bar.addTab(label)
        return index

    def tabBar(self):
        return self._tab_bar

    def count(self):
        return self._tab_bar.count()

    def tabText(self, index):
        return self._tab_bar.tabText(index)

    def setCurrentIndex(self, index):
        self._tab_bar.setCurrentIndex(index)

    def currentIndex(self):
        return self._tab_bar.currentIndex()


class ResultCardDelegate(QStyledItemDelegate):
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.data(Qt.ItemDataRole.UserRole) is not None:
            option.text = ""


FESTIVAL_ILLUSTRATION = b'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 88 52">
<path fill="#203965" d="M0 0h88v52H0z"/><circle cx="69" cy="12" r="6" fill="#FFD78E"/>
<path fill="#305887" d="M0 42 18 27 36 41 59 24 88 42v10H0z"/>
<path d="M0 6Q44 28 88 5" fill="none" stroke="#C0D8FA" stroke-width="1.4"/>
<path fill="#FFAE9D" d="m9 10 11 3-7 8z m47 6 11-3-3 11z"/>
<path fill="#9DDDF6" d="m28 15 12 2-6 9z m46-4 10-4-2 11z"/>
<path fill="#FFD78E" d="m43 17 11-1-5 10z"/><path fill="#E8F1FF" d="m22 39 13-10 13 10H22z"/>
<path fill="#AEC7EB" d="M25 39h20v9H25z"/><path fill="#FCC4B5" d="m50 40 11-9 11 9H50z"/>
<path fill="#ECA392" d="M53 40h16v8H53z"/></svg>'''


def festival_thumbnail(photo):
    canvas = QPixmap(176, 104)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    bounds = QRectF(0, 0, 176, 104)
    clip.addRoundedRect(bounds, 16, 16)
    painter.setClipPath(clip)
    source = QPixmap(str(report_asset_path(photo["filename"]))) if photo else QPixmap()
    if not source.isNull():
        fit = photo.get("fit")
        if fit:
            painter.fillRect(bounds, QColor("#101C36"))
        crop = source.scaled(canvas.size(), Qt.AspectRatioMode.KeepAspectRatio if fit else Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                             Qt.TransformationMode.SmoothTransformation)
        y = 0 if photo.get("align_top") else (104 - crop.height()) // 2
        painter.drawPixmap((176 - crop.width()) // 2, y, crop)
    else:
        QSvgRenderer(FESTIVAL_ILLUSTRATION).render(painter, bounds)
    painter.end()
    canvas.setDevicePixelRatio(2)
    return canvas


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
        frame = QVBoxLayout(root)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.setSpacing(0)
        header = QFrame()
        header.setObjectName("top-navigation")
        header.setFixedHeight(60)
        nav_row = QHBoxLayout(header)
        nav_row.setContentsMargins(26, 0, 26, 0)
        nav_row.setSpacing(16)
        frame.addWidget(header)
        brand = QLabel()
        brand.setObjectName("festiq-logo")
        brand.setAccessibleName("FestiQ — Four perspectives, one decision")
        logo = QPixmap(str(BRAND_DIR / "festiq-sidebar.png"))
        if logo.isNull():
            brand.setText("FestiQ")
            brand.setStyleSheet(f"color:{SURFACE};font-size:30px;font-weight:800;")
        else:
            logo.setDevicePixelRatio(3)
            brand.setPixmap(logo.scaledToWidth(420, Qt.TransformationMode.SmoothTransformation))
        nav_row.addWidget(brand)
        self.navigation = QTabBar()
        self.navigation.setObjectName("navigation")
        self.navigation.setAccessibleName("주 메뉴")
        self.navigation.setDrawBase(False)
        self.navigation.setExpanding(False)
        nav_items = (
            ("fa5s.comments", "오케스트레이터"),
            ("fa5s.calendar-alt", "축제 탐색·승인"),
            ("fa5s.file-alt", "승인 기획서"),
            ("fa5s.cog", "기준정보 설정"),
            ("fa5s.users-cog", "팀 R&R"),
            ("fa5s.tasks", "캡스톤 WBS"),
        )
        for icon_name, label in nav_items:
            self.navigation.addTab(qta.icon(icon_name, color=ON_NAVY_TEXT), label.replace("&", "&&"))
        nav_row.addWidget(self.navigation)
        nav_row.addStretch()
        self.team_role_map_path = team_role_map_path()
        self.team_role_map_pdf_path = team_role_map_pdf_path()
        version = QLabel("Native desktop · v0.5")
        version.setStyleSheet(f"color:{ON_NAVY_MUTED};font-size:10px;")
        nav_row.addWidget(version)

        content = QWidget()
        content.setObjectName("workspace-content")
        content.setStyleSheet("QWidget#workspace-content{background:#EAF0FC;}")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(28, 22, 28, 24)
        content_layout.setSpacing(14)
        top = QHBoxLayout()
        self.page_title = QLabel("대화형 축제 오케스트레이터")
        self.page_title.setStyleSheet(f"font-size:32px;font-weight:850;color:{INK};")
        top.addWidget(self.page_title)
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

        self.workspace.addWidget(self._build_planning_workspace())
        self.workspace.addWidget(self._build_persona_settings_workspace())
        self.workspace.addWidget(self._build_team_roles_workspace())
        self.workspace.addWidget(self._build_presentation_wbs_workspace())
        content_layout.addWidget(self.workspace, 1)
        frame.addWidget(content, 1)
        self.navigation.currentChanged.connect(self._navigate)

    def _open_team_role_map(self, url=None):
        target = self.team_role_map_pdf_path if url and url.host() == "pdf" else self.team_role_map_path
        if target.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def _navigate(self, index: int):
        self.workspace.setCurrentIndex(index)

        titles = (
            "대화형 축제 오케스트레이터",
            "축제 탐색·승인",
            "승인된 근거로 만드는 기획서",
            "기준정보 설정",
            "팀 역할과 책임(R&R)",
            "1월 30일 최종 발표 WBS",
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
        self.pipeline_numbers = []
        self.pipeline_titles = []
        self.pipeline_agents = []
        for index, (icon_name, label, agent) in enumerate(stages):
            stage = QFrame()
            stage.setProperty("state", "pending")
            box = QHBoxLayout(stage)
            box.setContentsMargins(8, 7, 8, 7)
            box.setSpacing(7)
            marker = QVBoxLayout()
            marker.setSpacing(2)
            number = QLabel(f"{index + 1:02d}")
            number.setObjectName("pipeline-step-number")
            number.setFixedSize(22, 15)
            number.setAlignment(Qt.AlignmentFlag.AlignCenter)
            marker.addWidget(number)
            icon = QLabel()
            icon.setPixmap(qta.icon(icon_name, color=MUTED).pixmap(14, 14))
            marker.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)
            box.addLayout(marker)
            copy = QVBoxLayout()
            copy.setSpacing(1)
            top = QLabel(label)
            sub = QLabel(agent)
            copy.addWidget(top)
            copy.addWidget(sub)
            box.addLayout(copy)
            self.pipeline_stages.append(stage)
            self.pipeline_icons.append(icon)
            self.pipeline_numbers.append(number)
            self.pipeline_titles.append(top)
            self.pipeline_agents.append(sub)
            layout.addWidget(stage, 1)
            if index < len(stages) - 1:
                layout.addWidget(PipelineConnector(), 0, Qt.AlignmentFlag.AlignVCenter)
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
                background, border, color, icon_color = GREEN_DARK, GREEN_DARK, SURFACE, FOCUS
            else:
                state = "pending"
                background, border, color, icon_color = CANVAS, BORDER, MUTED, MUTED
            stage.setProperty("state", state)
            stage.setStyleSheet(
                f"QFrame{{background:{background};border:1px solid {border};border-radius:9px;}}"
                "QLabel{background:transparent;border:none;}"
            )
            self.pipeline_icons[index].setPixmap(qta.icon(icons[index], color=icon_color).pixmap(14, 14))
            self.pipeline_numbers[index].setStyleSheet(
                f"QLabel#pipeline-step-number{{background:{FOCUS if state == 'current' else SURFACE};"
                f"color:{GREEN_DARK};border:1px solid {FOCUS if state == 'current' else BORDER};"
                "border-radius:4px;font-size:9px;font-weight:800;}"
            )
            self.pipeline_titles[index].setStyleSheet(f"color:{color};font-weight:800;font-size:11px;")
            self.pipeline_agents[index].setStyleSheet(
                f"color:{ON_NAVY_TEXT if state == 'current' else MUTED};font-size:8px;"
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
        run_layout.setContentsMargins(14, 11, 12, 11)
        run_icon = QLabel()
        run_icon.setPixmap(qta.icon("fa5s.bolt", color=FOCUS).pixmap(23, 23))
        run_layout.addWidget(run_icon)
        run_copy = QVBoxLayout()
        run_title = QLabel("새 브리핑")
        run_title.setStyleSheet("color:white;font-size:14px;font-weight:800;")
        run_description = QLabel("조건 기반 자료 수집·분석")
        run_description.setStyleSheet(f"color:{ON_NAVY_TEXT};font-size:11px;")
        run_copy.addWidget(run_title)
        run_copy.addWidget(run_description)
        run_layout.addLayout(run_copy)
        run_layout.addStretch()
        self.run_button = QPushButton("검색·분석")
        self.run_button.setIcon(qta.icon("fa5s.play", color=GREEN_DARK))
        self.run_button.setStyleSheet(
            f"background:{SURFACE};color:{GREEN_DARK};border:none;min-height:36px;padding:0 12px;font-weight:800;"
        )
        self.run_button.clicked.connect(self.run_morning_async)
        run_layout.addWidget(self.run_button)
        pipeline = self._build_pipeline()

        condition_card = self._card(name="event-condition-card")
        condition_layout = QVBoxLayout(condition_card)
        condition_layout.setContentsMargins(18, 13, 18, 14)
        condition_layout.setSpacing(8)
        condition_header = QHBoxLayout()
        condition_title = QLabel("행사 조건")
        condition_title.setStyleSheet(f"color:{INK};font-size:14px;font-weight:800;")
        condition_note = QLabel("선택 입력 · 모두 비워두어도 바로 검색·분석할 수 있습니다")
        condition_note.setProperty("class", "muted")
        condition_header.addWidget(condition_title)
        condition_header.addSpacing(8)
        condition_header.addWidget(condition_note)
        condition_header.addStretch()
        reset = QPushButton("초기화")
        reset.setObjectName("event-condition-reset")
        reset.setStyleSheet(f"min-height:26px;padding:0 10px;color:{MUTED};font-size:11px;")
        reset.clicked.connect(self._reset_event_conditions)
        condition_header.addWidget(reset)
        condition_layout.addLayout(condition_header)
        fields = QGridLayout()
        fields.setHorizontalSpacing(10)
        fields.setVerticalSpacing(4)
        self.event_condition_inputs = {}

        purpose_label = QLabel("행사 목적")
        purpose_label.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:800;")
        arrow = (BRAND_DIR / "chevron.svg").as_posix()
        purposes = ("지역 상권 활성화", "지역 문화 홍보", "관광객 유치", "주민 교류", "문화예술 체험", "가족 프로그램 운영")
        purpose_editor = ConditionChoice("목적 선택", ((label, label) for label in purposes), arrow, custom_unit="text")
        purpose_editor.setObjectName("event-condition-event_purpose")
        purpose_label.setBuddy(purpose_editor)
        self.event_condition_inputs["event_purpose"] = purpose_editor
        fields.addWidget(purpose_label, 0, 0)
        fields.addWidget(purpose_editor, 1, 0)
        fields.setColumnStretch(0, 2)

        participants = [(f"{value:,}명", value) for value in (50, 100, 200, 300, 500, 1000, 3000, 5000, 10000)]
        budgets = [(f"{value}만원", value * 10_000) for value in (100, 300, 500, 800, 1000, 1200, 2000, 3000, 5000, 10000)]
        range_specs = (
            ("행사 참여인원", "participant_min", "participant_max", "최소 인원", "최대 인원", participants),
            ("예산한도", "budget_min", "budget_max", "최소 예산", "최대 예산", budgets),
            ("행사기간", "event_start", "event_end", "시작일", "종료일", None),
        )
        for column, (label_text, from_key, to_key, from_hint, to_hint, options) in enumerate(range_specs, 1):
            label = QLabel(label_text)
            label.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:800;")
            fields.addWidget(label, 0, column)
            range_widget = QWidget()
            range_layout = QHBoxLayout(range_widget)
            range_layout.setContentsMargins(0, 0, 0, 0)
            range_layout.setSpacing(5)
            for key, hint in ((from_key, from_hint), (to_key, to_hint)):
                if options is None:
                    editor = ConditionDate(hint, arrow)
                else:
                    unit = "원" if key.startswith("budget") else "명"
                    editor = ConditionChoice(hint, options, arrow, custom_unit=unit)
                editor.setObjectName(f"event-condition-{key}")
                self.event_condition_inputs[key] = editor
                range_layout.addWidget(editor, 1)
                if key == from_key:
                    label.setBuddy(editor)
                    separator = QLabel("–")
                    separator.setStyleSheet(f"color:{MUTED};font-weight:800;")
                    range_layout.addWidget(separator)
            fields.addWidget(range_widget, 1, column)
            fields.setColumnStretch(column, 3)
        condition_layout.addLayout(fields)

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
        layout.addWidget(condition_card)
        layout.addWidget(chat_card, 1)
        controls = QHBoxLayout()
        controls.setSpacing(13)
        controls.addWidget(run_panel, 3)
        controls.addWidget(pipeline, 8)
        layout.addLayout(controls)
        return page

    def _reset_event_conditions(self):
        for editor in self.event_condition_inputs.values():
            editor.reset()

    def _collect_event_conditions(self):
        return {key: value for key, editor in self.event_condition_inputs.items()
                if (value := editor.condition_value()) is not None}

    def _build_approval_workspace(self):
        page = QWidget()
        page.setObjectName("approval-workspace")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        scroll = QScrollArea()
        scroll.setObjectName("approval-dashboard-scroll")
        scroll.setWidgetResizable(True)
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(12)

        insight_card = self._card(name="briefing-snapshot-card")
        insight_layout = QVBoxLayout(insight_card)
        insight_layout.setContentsMargins(20, 16, 20, 16)
        header = QHBoxLayout()
        header_copy = QVBoxLayout()
        title = QLabel("승인 검토 대시보드")
        title.setProperty("class", "section-title")
        approval_helper = QLabel("수집 자료·수요 범위·운영 정원·근거 상태를 함께 확인한 뒤 승인하세요.")
        approval_helper.setWordWrap(True)
        approval_helper.setProperty("class", "muted")
        header_copy.addWidget(title)
        header_copy.addWidget(approval_helper)
        header.addLayout(header_copy, 1)
        self.approval_condition_summary = QLabel("행사 조건 정보 없음")
        self.approval_condition_summary.setWordWrap(True)
        self.approval_condition_summary.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN_DARK};padding:8px 11px;border-radius:8px;font-size:10px;font-weight:700;"
        )
        header.addWidget(self.approval_condition_summary, 1)
        insight_layout.addLayout(header)
        self.snapshot_title = QLabel("브리핑 없음")
        self.snapshot_title.setWordWrap(True)
        self.snapshot_title.setStyleSheet(f"font-size:15px;font-weight:800;color:{INK};")
        insight_layout.addWidget(self.snapshot_title)
        self.snapshot_summary = QLabel("브리핑을 실행하면 핵심 지표와 수요 범위가 표시됩니다.")
        self.snapshot_summary.setWordWrap(True)
        self.snapshot_summary.setProperty("class", "muted")
        insight_layout.addWidget(self.snapshot_summary)
        body_layout.addWidget(insight_card)

        kpis = QHBoxLayout()
        self.approval_kpi_news = KpiCard("수집 뉴스", "fa5s.newspaper")
        self.approval_kpi_festivals = KpiCard("공공 축제·행사", "fa5s.map-marked-alt")
        self.approval_kpi_actuals = KpiCard("실제 참여 근거", "fa5s.clipboard-check")
        self.approval_kpi_capacity = KpiCard("검토 운영 정원", "fa5s.users", "#405875", priority="primary")
        for card in (
            self.approval_kpi_capacity,
            self.approval_kpi_actuals,
            self.approval_kpi_festivals,
            self.approval_kpi_news,
        ):
            kpis.addWidget(card, 1)
        body_layout.addLayout(kpis)

        # Kept as non-visible state models for the briefing screen and regression checks.
        self.approval_demand_visual = DemandRangePlot()
        self.approval_evidence_visual = EvidenceQualityWidget()
        self.approval_demand_visual.hide()
        self.approval_evidence_visual.hide()

        recommendation_section = self._card(name="festival-recommendation-section")
        recommendation_layout = QVBoxLayout(recommendation_section)
        recommendation_layout.setContentsMargins(20, 18, 20, 18)
        recommendation_title = QLabel("승인할 축제 복수 선택 · 1~4추천")
        recommendation_title.setProperty("class", "section-title")
        recommendation_layout.addWidget(recommendation_title)
        recommendation_helper = QLabel(
            "사용자 성향 우선순위, 등록 정보의 완성도, 직접 연결된 기사와 설명 키워드를 함께 비교합니다. "
            "추천은 승인 대신이 아니며, 승인할 축제를 하나 이상 직접 체크해야 합니다."
        )
        recommendation_helper.setWordWrap(True)
        recommendation_helper.setProperty("class", "muted")
        recommendation_layout.addWidget(recommendation_helper)
        recommendation_grid = QGridLayout()
        recommendation_grid.setHorizontalSpacing(10)
        recommendation_grid.setVerticalSpacing(10)
        self.recommendation_group = QButtonGroup(recommendation_section)
        self.recommendation_group.setExclusive(False)
        self.recommendation_cards = []
        self.recommendation_radios = []
        self.recommendation_name_labels = []
        self.recommendation_meta_labels = []
        self.recommendation_reason_labels = []
        self.current_recommendations = []
        for index in range(4):
            card = self._card(name=f"festival-recommendation-{index + 1}")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 12, 14, 12)
            radio = QCheckBox(f"{index + 1}추천 · 승인 후보에 포함")
            radio.setStyleSheet(f"color:{GREEN};font-size:12px;font-weight:900;")
            self.recommendation_group.addButton(radio, index)
            radio.clicked.connect(lambda _checked=False, row=index: self._select_recommendation(row))
            card_layout.addWidget(radio)
            name_label = QLabel("후보 없음")
            name_label.setWordWrap(True)
            name_label.setStyleSheet(f"color:{INK};font-size:15px;font-weight:850;")
            card_layout.addWidget(name_label)
            meta_label = QLabel("검색 결과가 부족합니다.")
            meta_label.setWordWrap(True)
            meta_label.setProperty("class", "muted")
            card_layout.addWidget(meta_label)
            reason_label = QLabel("추가 축제 수집 후 비교할 수 있습니다.")
            reason_label.setWordWrap(True)
            reason_label.setStyleSheet(f"background:{GREEN_SOFT};color:{GREEN_DARK};padding:8px;border-radius:7px;font-size:10px;")
            card_layout.addWidget(reason_label)
            recommendation_grid.addWidget(card, index // 2, index % 2)
            self.recommendation_cards.append(card)
            self.recommendation_radios.append(radio)
            self.recommendation_name_labels.append(name_label)
            self.recommendation_meta_labels.append(meta_label)
            self.recommendation_reason_labels.append(reason_label)
        recommendation_layout.addLayout(recommendation_grid)
        selected_heading = QLabel("선택한 축제 근거 원문 · 기사·공문·공지")
        selected_heading.setProperty("class", "section-title")
        recommendation_layout.addWidget(selected_heading)
        self.selected_festival_report = QTextBrowser()
        self.selected_festival_report.setObjectName("selected-festival-report")
        self.selected_festival_report.setOpenExternalLinks(True)
        self.selected_festival_report.setMinimumHeight(150)
        self.selected_festival_report.setMaximumHeight(230)
        self.selected_festival_report.setHtml(f'<p style="color:{MUTED};">위 추천 후보 중 승인할 축제를 선택해 주세요.</p>')
        recommendation_layout.addWidget(self.selected_festival_report)
        body_layout.addWidget(recommendation_section)

        tables = QHBoxLayout()
        self.approval_news_table = self._table(("뉴스 제목", "출처"))
        self.other_results_table = self._table(("기타 검색 축제", "장소", "기간"))
        self.other_results_table.setObjectName("other-search-results")
        self.other_results_table.cellClicked.connect(self._other_result_clicked)
        self.approval_festival_table = self._table(("행사명", "장소", "기준일"))
        self.approval_festival_table.hide()
        self.approval_news_table.setMinimumHeight(180)
        self.other_results_table.setMinimumHeight(180)
        tables.addWidget(self._table_card("그 외 수집 뉴스·검색 근거", self.approval_news_table), 1)
        tables.addWidget(self._table_card("그 외 검색한 축제", self.other_results_table), 1)
        body_layout.addLayout(tables)
        scroll.setWidget(body)
        self.festival_tabs = LeftTabWidget()
        self.festival_tabs.tabBar().setStyleSheet(
            f"QTabBar::tab{{background:#E8EEF9;color:{MUTED};padding:8px 16px;font-weight:750;}}"
            f"QTabBar::tab:selected{{background:{GREEN_DARK};color:white;border-radius:6px;}}"
        )
        self.festival_tabs.addTab(self._build_calendar_workspace(), "축제 탐색")
        self.festival_tabs.addTab(scroll, "브리핑 검토·승인")
        layout.addWidget(self.festival_tabs, 1)

        footer = self._card(name="approval-action-bar")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(16, 10, 12, 10)
        self.approval_status = QLabel("검토 대기")
        self.approval_status.setWordWrap(True)
        self.approval_status.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN};padding:10px 13px;border-radius:8px;font-weight:750;"
        )
        footer_layout.addWidget(self.approval_status, 1)
        self.approve_button = QPushButton("선택한 축제 일괄 승인")
        self.approve_button.clicked.connect(self.approve_current)
        self.create_plan_button = QPushButton("승인 근거로 기획서 생성")
        self.create_plan_button.setObjectName("primary-button")
        self.create_plan_button.clicked.connect(self.create_plan)
        footer_layout.addWidget(self.approve_button)
        footer_layout.addWidget(self.create_plan_button)
        layout.addWidget(footer)
        footer.hide()
        self.festival_tabs.tabBar().currentChanged.connect(lambda index: footer.setVisible(index == 1))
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
            f"QFrame#briefing-context-band{{background:{CANVAS};border:1px solid {BORDER};border-radius:10px;}}"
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
        page.setStyleSheet("QWidget#calendar-workspace{background:#EAF0FC;border-radius:12px;}")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(12)
        layout = QHBoxLayout()
        layout.setSpacing(10)

        calendar_card = self._card()
        calendar_layout = QVBoxLayout(calendar_card)
        calendar_layout.setContentsMargins(10, 9, 10, 8)
        self.calendar_widget = FestivalCalendarWidget()
        outer.addWidget(self.calendar_widget.filters)
        outer.addLayout(layout, 1)
        self.calendar_widget.festival_selected.connect(self._show_calendar_detail)
        calendar_layout.addWidget(self.calendar_widget, 1)
        layout.addWidget(calendar_card, 2)

        detail_card = self._card()
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(15, 14, 15, 12)
        detail_layout.setSpacing(8)
        results_header = QHBoxLayout()
        self.calendar_result_summary = QLabel()
        self.calendar_result_summary.setWordWrap(True)
        self.calendar_result_summary.setStyleSheet(f"font-size:21px;font-weight:900;color:{INK};")
        results_header.addWidget(self.calendar_result_summary, 1)
        self.calendar_result_count = QLabel()
        self.calendar_result_count.setStyleSheet("background:#DFE9FF;color:#1745AF;border-radius:10px;padding:4px 8px;font-weight:800;")
        results_header.addWidget(self.calendar_result_count, 0, Qt.AlignmentFlag.AlignVCenter)
        detail_layout.addLayout(results_header)
        self.calendar_overlap_label = QLabel()
        self.calendar_overlap_label.setProperty("class", "muted")
        detail_layout.addWidget(self.calendar_overlap_label)
        self.calendar_result_list = QListWidget()
        self.calendar_result_list.setItemDelegate(ResultCardDelegate(self.calendar_result_list))
        self.calendar_result_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.calendar_result_list.setStyleSheet(f"QListWidget{{background:{SURFACE};border:none;color:{INK};outline:none;}} QListWidget::item{{border-bottom:1px solid #E5EAF2;}} QListWidget::item:selected{{background:#EAF1FF;border-radius:6px;}}")
        self.calendar_result_list.setMinimumHeight(65)
        self.calendar_result_list.setMaximumHeight(155)
        self.calendar_result_list.itemClicked.connect(self._show_calendar_result)
        self.calendar_result_list.itemActivated.connect(self._show_calendar_result)
        detail_layout.addWidget(self.calendar_result_list)
        self.calendar_add_candidate = QPushButton("승인 후보에 추가 →")
        self.calendar_add_candidate.setObjectName("primary-button")
        self.calendar_add_candidate.setStyleSheet(f"QPushButton:enabled{{background:{GREEN_DARK};font-size:14px;font-weight:850;min-height:37px;}}")
        self.calendar_add_candidate.setEnabled(False)
        self.calendar_add_candidate.clicked.connect(self._add_calendar_candidate)
        review = QPushButton("브리핑 검토·승인 보기")
        review.clicked.connect(lambda: self.festival_tabs.setCurrentIndex(1))
        actions = QHBoxLayout()
        actions.addWidget(review)
        actions.addWidget(self.calendar_add_candidate, 1)
        detail_scroll = QScrollArea()
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setMinimumHeight(96)
        detail_scroll.setStyleSheet("QScrollArea{background:white;border:none;}")
        detail_body = QWidget()
        detail_body.setStyleSheet("background:white;")
        detail_scroll.setWidget(detail_body)
        detail_layout.addWidget(detail_scroll, 3)
        detail_layout.addLayout(actions)
        detail_layout = QVBoxLayout(detail_body)
        detail_layout.setContentsMargins(0, 4, 5, 4)
        guide_heading = QLabel("네 가지 기획 관점")
        guide_heading.setStyleSheet(f"border-top:1px solid {BORDER};padding-top:8px;color:{INK};font-size:16px;font-weight:850;")
        detail_layout.addWidget(guide_heading)
        for title, icon, tint, fill, prompt in (
            ("부스트", "fa5s.bullhorn", "#214FCB", "#E1EBFF", "인근 행사와 공동 홍보 기회 확인"),
            ("버디", "fa5s.calculator", "#08794B", "#DAF4E7", "예산과 장비 대여 조건 비교"),
            ("루미", "fa5s.lightbulb", "#6633B5", "#EFE3FC", "같은 기간 연계 체험 검토"),
            ("세이프", "fa5s.shield-alt", "#AE4B12", "#FFF0DB", "일정·동선 중복과 안전 확인"),
        ):
            guide = QHBoxLayout()
            glyph = QLabel()
            glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            glyph.setFixedSize(25, 25)
            glyph.setPixmap(qta.icon(icon, color=tint).pixmap(13, 13))
            glyph.setStyleSheet(f"background:{fill};border-radius:12px;")
            name = QLabel(title)
            name.setStyleSheet(f"color:{tint};font-size:12px;font-weight:850;")
            name.setFixedWidth(39)
            copy = QLabel(prompt)
            copy.setWordWrap(True)
            copy.setStyleSheet(f"color:{INK};font-size:11px;")
            guide.addWidget(glyph)
            guide.addWidget(name)
            guide.addWidget(copy, 1)
            detail_layout.addLayout(guide)
        detail_layout.addSpacing(6)
        self.calendar_detail_title = QLabel("축제를 선택해 주세요")
        self.calendar_detail_title.setWordWrap(True)
        self.calendar_detail_title.setStyleSheet(f"font-size:17px;font-weight:850;color:{INK};")
        detail_layout.addWidget(self.calendar_detail_title)
        self.calendar_photo_credit = QLabel()
        self.calendar_photo_credit.setTextFormat(Qt.TextFormat.RichText)
        self.calendar_photo_credit.setWordWrap(True)
        self.calendar_photo_credit.setOpenExternalLinks(True)
        self.calendar_photo_credit.setStyleSheet(f"color:{MUTED};font-size:11px;")
        self.calendar_photo_credit.hide()
        detail_layout.addWidget(self.calendar_photo_credit)
        detail_layout.addSpacing(2)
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
            f"background:{CANVAS};color:{INK};padding:12px;border-radius:8px;font-size:12px;"
        )
        detail_layout.addWidget(self.calendar_detail_description)
        related_label = QLabel("관련 기사")
        related_label.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:800;")
        detail_layout.addWidget(related_label)
        self.calendar_related_articles = QTextBrowser()
        self.calendar_related_articles.setObjectName("calendar-related-articles")
        self.calendar_related_articles.setOpenExternalLinks(True)
        self.calendar_related_articles.setMinimumHeight(68)
        self.calendar_related_articles.setStyleSheet(
            f"background:{CANVAS};color:{INK};border:1px solid {BORDER};border-radius:8px;padding:8px;"
        )
        self.calendar_news = []
        self._render_calendar_articles([])
        detail_layout.addWidget(self.calendar_related_articles, 1)
        detail_card.setMinimumWidth(280)
        layout.addWidget(detail_card, 1)
        self.calendar_widget.results_changed.connect(self._render_calendar_results)
        self.calendar_widget.scope_choice.currentIndexChanged.connect(self._apply_calendar_scope)
        self._render_calendar_results()
        return page

    @staticmethod
    def _calendar_key(row):
        return tuple(str(row.get(field) or "").strip() for field in (
            "name", "start_date", "end_date", "venue", "address", "id", "festival_id",
        ))

    def _apply_calendar_scope(self, *_args, jump=True):
        briefings = getattr(self, "calendar_briefings", [])
        history = self.calendar_widget.scope_choice.currentIndex() == 1
        rows, news_by_row = {}, {}
        ambiguous_rows = set()
        self.calendar_news = []
        self.calendar_ambiguous_names = set()
        for briefing in (briefings[1:] if history else briefings[:1]):
            payload = briefing.get("payload", {})
            if history and payload.get("data_mode") == "demo":
                continue
            festivals = payload.get("festivals") or []
            news = payload.get("news") or []
            ambiguous = ambiguous_festival_names(festivals)
            for row in festivals:
                key = self._calendar_key(row)
                if key not in rows:
                    rows[key] = row
                    news_by_row[key] = news
                    if key[0] in ambiguous:
                        ambiguous_rows.add(key)
            if not history:
                self.calendar_news = list(news)
                self.calendar_ambiguous_names = ambiguous
        self.calendar_news_by_row = news_by_row
        self.calendar_ambiguous_rows = ambiguous_rows
        self.calendar_widget.set_festivals(rows.values(), jump=jump)

    def _show_calendar_result(self, item):
        row = item.data(Qt.ItemDataRole.UserRole)
        if row is not None:
            self._show_calendar_detail(row)

    def _render_calendar_results(self):
        calendar = self.calendar_widget
        first, last = calendar.active_period
        if not calendar.selected_period:
            period = f"{first.year}년 {first.month}월"
        elif first == last:
            period = f"{first.month}월 {first.day}일"
        elif first.year == last.year and first.month == last.month:
            period = f"{first.month}월 {first.day}일–{last.day}일"
        else:
            period = f"{first:%Y.%m.%d}–{last:%Y.%m.%d}"
        self.calendar_result_summary.setText(period)
        self.calendar_result_count.setText(f"축제 {len(calendar.result_rows)}건")
        self.calendar_overlap_label.setText(f"일정 겹침 {calendar.overlap_days}일")
        self.calendar_result_list.clear()
        for row in calendar.result_rows:
            dates = festival_date_range(row)
            if not dates:
                continue
            start, end = dates
            place = festival_location_label(row)
            item = QListWidgetItem(f"{festival_display_name(row)}\n{start:%Y.%m.%d}–{end:%Y.%m.%d} · {place}")
            item.setToolTip(item.text())
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.calendar_result_list.addItem(item)
            self._set_calendar_result_card(item, row, start, end)
        if not calendar.result_rows:
            self.calendar_result_list.addItem("이 기간에 조회된 축제가 없습니다.")
            self.calendar_result_list.item(0).setFlags(Qt.ItemFlag.NoItemFlags)
        self.calendar_result_list.setFixedHeight(min(194, 5 + max(1, len(calendar.result_rows)) * 63))
        selected = getattr(self, "calendar_selected_row", None)
        visible = calendar.result_rows + ([] if calendar.selected_period else calendar.unscheduled_festivals)
        selected = next((row for row in visible if selected and self._calendar_key(row) == self._calendar_key(selected)), None)
        if selected is not None:
            self._show_calendar_detail(selected)
        elif calendar.result_rows:
            self._show_calendar_detail(calendar.result_rows[0])
        else:
            self._reset_calendar_detail()

    def _set_calendar_result_card(self, item, row, start, end):
        card = QWidget()
        card.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(5, 4, 6, 4)
        layout.setSpacing(9)
        mark = QLabel()
        mark.setObjectName("festival-thumbnail")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(88, 52)
        photo = festival_reference_photo(row.get("name"), start.isoformat())
        kind = photo.get("kind", "과거 참고 사진") if photo else "일러스트"
        caption = " · ".join((kind, photo["label"], photo["photographer"])) if photo else "축제 분위기 일러스트 · 실제 행사 사진 아님"
        if photo and photo.get("license"):
            caption += f" · {photo['license']}"
        mark.setPixmap(festival_thumbnail(photo))
        mark.setToolTip(caption)
        mark.setAccessibleName(caption)
        item.setToolTip(f"{item.text()}\n{caption}")
        layout.addWidget(mark)
        text = QVBoxLayout()
        text.setSpacing(1)
        name = QLabel(festival_display_name(row))
        date_text = f"{start:%m.%d}" if start == end else f"{start:%m.%d}–{end:%m.%d}"
        meta = QLabel(f"{date_text}  ·  {festival_location_label(row)}")
        for label in (name, meta):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setMinimumWidth(0)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            text.addWidget(label)
        image_kind = QLabel(kind)
        image_kind.setStyleSheet(f"color:{MUTED};font-size:10px;")
        text.addWidget(image_kind)
        name.setStyleSheet(f"color:{INK};font-size:13px;font-weight:850;")
        meta.setStyleSheet(f"color:{MUTED};font-size:11px;")
        layout.addLayout(text, 1)
        arrow = QLabel("›")
        arrow.setStyleSheet(f"color:{MUTED};font-size:19px;font-weight:800;")
        layout.addWidget(arrow)
        item.setSizeHint(card.sizeHint().expandedTo(mark.size()))
        self.calendar_result_list.setItemWidget(item, card)

    def _calendar_candidate_check(self):
        row = getattr(self, "calendar_selected_row", None)
        if not row or not row.get("name") or self.calendar_widget.scope_choice.currentIndex() != 0:
            return None
        candidates = self.current_recommendations + getattr(self, "current_other_recommendations", [])
        checks = self.recommendation_radios[:len(self.current_recommendations)] + getattr(self, "other_recommendation_checks", [])
        return next((check for candidate, check in zip(candidates, checks)
                     if self._calendar_key(candidate["festival"]) == self._calendar_key(row) and check.isEnabled()), None)

    def _add_calendar_candidate(self):
        checkbox = self._calendar_candidate_check()
        if checkbox is None:
            return
        if not checkbox.isChecked():
            checkbox.click()
        self.festival_tabs.setCurrentIndex(1)

    def _detail_line(self, title: str, value: str):
        label = QLabel(f"{title}\n{value}")
        label.setWordWrap(True)
        label.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN_DARK};padding:10px 12px;border-radius:8px;font-size:12px;"
        )
        label.setProperty("detail-title", title)
        return label

    def _show_calendar_detail(self, festival):
        self.calendar_selected_row = festival
        self.calendar_add_candidate.setEnabled(self._calendar_candidate_check() is not None)
        self.calendar_detail_title.setText(festival.get("name") or "이름 없는 축제")
        date_range = festival_date_range(festival)
        photo = festival_reference_photo(festival.get("name"), date_range[0].isoformat() if date_range else None)
        self.calendar_photo_credit.setVisible(photo is not None)
        if photo:
            credits = [photo.get("kind", "과거 참고 사진"), photo["label"], photo["photographer"]]
            if photo.get("license"):
                credits.append(photo["license"])
            self.calendar_photo_credit.setText(
                f'{escape(" · ".join(credits))} · <a href="{escape(photo["source"])}">이미지 출처</a>'
            )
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
        official = [
            {"title": doc.get("title"), "link": doc.get("url"), "source": "공식 공지"}
            for doc in festival.get("documents", [])
        ]
        if festival.get("source_url"):
            official.insert(0, {"title": "공식 일정 원문", "link": festival["source_url"], "source": "공식 자료"})
        self._render_calendar_articles(official + self._related_news_for_festival(festival))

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
        festival_id = str(festival.get("festival_id") or festival.get("id") or "").strip().lower()
        ranked = []
        key = self._calendar_key(festival)
        history = self.calendar_widget.scope_choice.currentIndex() == 1
        news = self.calendar_news_by_row.get(key, []) if history else self.calendar_news
        requires_id = (key in self.calendar_ambiguous_rows if history
                       else key[0] in self.calendar_ambiguous_names)
        for index, article in enumerate(news):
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
            if (requires_id or explicit_ids) and (
                not festival_id or festival_id not in {str(value).strip().lower() for value in explicit_ids}
            ):
                continue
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
            date_text = escape(str(article.get("published_at") or "")[:10])
            summary = escape(str(article.get("summary") or ""))
            meta = f"{source} · {date_text}" if date_text else source
            rows.append(f'<p style="margin:0 0 10px 0;">{headline}<br><span style="color:{MUTED};font-size:10px;">{meta}</span>'
                        + (f"<br>{summary}" if summary else "") + "</p>")
        self.calendar_related_articles.setHtml("".join(rows))

    def _reset_calendar_detail(self):
        self.calendar_photo_credit.hide()
        self.calendar_selected_row = None
        self.calendar_add_candidate.setEnabled(False)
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

    def _build_team_roles_workspace(self):
        page = QWidget()
        page.setObjectName("team-roles-workspace")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        toolbar = self._card(name="team-roles-toolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(16, 10, 16, 10)
        heading = QLabel("전체 역할분담도")
        heading.setStyleSheet(f"font-size:15px;font-weight:800;color:{INK};")
        note = QLabel("앱 화면 안에서 역할·프로세스·모듈 책임을 바로 확인합니다.")
        note.setProperty("class", "muted")
        toolbar_layout.addWidget(heading)
        toolbar_layout.addWidget(note)
        toolbar_layout.addStretch()
        pdf_button = QPushButton("PDF 다운로드")
        pdf_button.setObjectName("team-role-pdf-button")
        pdf_button.setIcon(qta.icon("fa5s.file-pdf", color="white"))
        pdf_button.setProperty("class", "primary")
        pdf_button.setStyleSheet(f"background:{GREEN};color:white;border:none;")
        pdf_button.clicked.connect(lambda: self._open_team_role_map(QUrl("team-role://pdf")))
        toolbar_layout.addWidget(pdf_button)
        layout.addWidget(toolbar)

        self.team_role_web_view = QWebEngineView()
        self.team_role_web_view.setObjectName("team-role-map-view")
        self.team_role_web_view.setUrl(QUrl.fromLocalFile(str(self.team_role_map_path)))
        layout.addWidget(self.team_role_web_view, 1)
        return page

    def _build_presentation_wbs_workspace(self):
        page = QWidget()
        page.setObjectName("presentation-wbs-workspace")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        summary = self._card(name="presentation-wbs-summary")
        summary_layout = QHBoxLayout(summary)
        summary_layout.setContentsMargins(18, 14, 18, 14)
        title_box = QVBoxLayout()
        deadline = QLabel("FINAL PRESENTATION · 2027.01.30 SAT")
        deadline.setStyleSheet(f"color:{GREEN};font-size:11px;font-weight:900;letter-spacing:1px;")
        title = QLabel("R&R 6개 모듈 · 51개 세부업무 · 주차별 병렬 간트")
        title.setStyleSheet(f"color:{INK};font-size:18px;font-weight:800;")
        self.wbs_parallel_rule = QLabel(
            "R&R의 주도·연동·검증·수정·템플릿·배포 책임을 개인별 17개 업무로 세분화했습니다. "
            "고아름, 권혁, 황길종은 앞 사람의 완료를 기다리지 않고 기능 계약·목업·테스트 데이터로 병렬 진행하며 구간 말에만 통합 점검합니다."
        )
        self.wbs_parallel_rule.setObjectName("wbs-parallel-rule")
        self.wbs_parallel_rule.setWordWrap(True)
        self.wbs_parallel_rule.setStyleSheet(f"color:{MUTED};font-size:12px;line-height:1.45;")
        title_box.addWidget(deadline)
        title_box.addWidget(title)
        title_box.addWidget(self.wbs_parallel_rule)
        summary_layout.addLayout(title_box, 1)
        days = QLabel("D-DAY\n1월 30일")
        days.setAlignment(Qt.AlignmentFlag.AlignCenter)
        days.setFixedSize(112, 72)
        days.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN};border:1px solid {BORDER};"
            "border-radius:12px;font-size:16px;font-weight:900;"
        )
        summary_layout.addWidget(days)
        layout.addWidget(summary)

        week_labels = ("12/29–1/3", "1/4–1/10", "1/11–1/17", "1/18–1/24", "1/25–1/29", "1/30")
        self.wbs_table = QTableWidget(len(PRESENTATION_WBS), 8)
        self.wbs_table.setObjectName("presentation-wbs-table")
        self.wbs_table.setHorizontalHeaderLabels(("업무 · 소요기간", "담당자", *week_labels))
        self.wbs_table.verticalHeader().setVisible(False)
        self.wbs_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.wbs_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.wbs_table.setWordWrap(True)
        self.wbs_table.setColumnWidth(0, 280)
        self.wbs_table.setColumnWidth(1, 80)
        header = self.wbs_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        for column in range(2, 8):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        owner_colors = {
            "고아름": ("#EDF4FC", "#315C83", "#385F85"),
            "권혁": ("#E8EDF5", GREEN_DARK, "#243654"),
            "황길종": ("#F0F3F8", "#4E6078", "#5C718B"),
        }
        for row, (task, owner, duration, start_week, end_week) in enumerate(PRESENTATION_WBS):
            self.wbs_table.setRowHeight(row, 58)
            background, foreground, bar_color = owner_colors[owner]

            task_item = QTableWidgetItem(f"{task}\n{duration}")
            task_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            task_item.setBackground(QColor(background))
            task_item.setForeground(QColor(INK))
            task_font = task_item.font()
            task_font.setBold(True)
            task_item.setFont(task_font)
            self.wbs_table.setItem(row, 0, task_item)

            owner_item = QTableWidgetItem(owner)
            owner_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            owner_item.setBackground(QColor(background))
            owner_item.setForeground(QColor(foreground))
            owner_font = owner_item.font()
            owner_font.setBold(True)
            owner_item.setFont(owner_font)
            self.wbs_table.setItem(row, 1, owner_item)

            for week in range(6):
                bar_text = ""
                if start_week <= week <= end_week:
                    if start_week == end_week:
                        bar_text = "시작→완료"
                    elif week == start_week:
                        bar_text = "시작  ━"
                    elif week == end_week:
                        bar_text = "━  완료"
                    else:
                        bar_text = "━━━━"
                bar_item = QTableWidgetItem(bar_text)
                bar_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if bar_text:
                    bar_item.setBackground(QColor(bar_color))
                    bar_item.setForeground(QColor("#FFFFFF"))
                    bar_font = bar_item.font()
                    bar_font.setBold(True)
                    bar_item.setFont(bar_font)
                self.wbs_table.setItem(row, week + 2, bar_item)
        layout.addWidget(self.wbs_table, 1)

        checkpoint = QLabel(
            "공동 체크포인트  ·  1/3 계약·검증 기준 동결  ·  1/10 핵심 기능  ·  1/17 통합본  ·  "
            "1/24 RC1  ·  1/29 코드·발표 동결  ·  1/30 최종 발표"
        )
        checkpoint.setWordWrap(True)
        checkpoint.setStyleSheet(
            f"background:{GREEN_DARK};color:white;border-radius:9px;padding:10px 14px;font-size:11px;font-weight:800;"
        )
        layout.addWidget(checkpoint)
        return page

    def _build_persona_settings_workspace(self):
        page = QWidget()
        page.setObjectName("persona-settings-workspace")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(12)

        self.master_data_tabs = LeftTabWidget()
        self.master_data_tabs.setObjectName("master-data-tabs")
        self.master_data_tabs.setStyleSheet(
            f"QTabBar#master-data-tab-bar{{background:transparent;border:none;}}"
            f"QTabBar#master-data-tab-bar::tab{{min-height:42px;padding:0 20px;margin-right:4px;background:transparent;color:{MUTED};border:none;border-bottom:3px solid transparent;font-size:13px;font-weight:800;}}"
            f"QTabBar#master-data-tab-bar::tab:hover{{color:{INK};background:{CANVAS};}}"
            f"QTabBar#master-data-tab-bar::tab:selected{{color:{GREEN};background:{SURFACE};border-bottom:3px solid {GREEN};}}"
            f"QStackedWidget#master-data-tab-content{{border-top:1px solid {BORDER};background:transparent;}}"
        )
        self.master_data_tabs.addTab(self._build_user_preference_tab(), "사용자 설정")
        persona_tab = QWidget()
        persona_layout = QVBoxLayout(persona_tab)
        persona_layout.setContentsMargins(0, 10, 0, 0)
        persona_layout.setSpacing(12)

        notice = QLabel(
            "네 에이전트가 같은 기획안을 검토할 때 사용하는 질문·근거·분석 단계·판단 기준입니다. "
            "저장한 변경사항은 다음 브리핑 조회부터 적용됩니다."
        )
        notice.setWordWrap(True)
        notice.setStyleSheet(
            f"background:{GREEN_SOFT};color:{GREEN_DARK};border:1px solid {BORDER};"
            "padding:11px 14px;border-radius:9px;font-weight:700;"
        )
        persona_layout.addWidget(notice)

        scroll = QScrollArea()
        scroll.setObjectName("persona-settings-scroll")
        scroll.setWidgetResizable(True)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.persona_editors = {}
        field_labels = (
            ("title", "이름"),
            ("type", "역할 유형"),
            ("thinking", "사고 방식"),
            ("question", "핵심 질문"),
            ("evidence", "근거자료"),
            ("steps", "분석 단계 4개"),
            ("criterion", "판단 기준"),
            ("preference", "선호 방향"),
            ("check", "검증 질문"),
        )
        for index, definition in enumerate(self.runtime.service.get_persona_definitions()):
            card = self._card(name=f"persona-settings-{definition['id']}")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 14, 16, 16)
            heading = QLabel(f"{index + 1:02d} · {definition['title']}  {definition['type']}")
            heading.setStyleSheet(f"font-size:17px;font-weight:800;color:{definition['accent']};")
            card_layout.addWidget(heading)
            form = QFormLayout()
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            form.setHorizontalSpacing(10)
            form.setVerticalSpacing(7)
            editors = {"id": definition["id"]}
            for field, label_text in field_labels:
                if field == "steps":
                    editor = QTextEdit()
                    editor.setPlainText("\n".join(definition[field]))
                    editor.setFixedHeight(72)
                else:
                    editor = QLineEdit()
                    editor.setText(definition[field])
                editor.setObjectName(f"persona-{definition['id']}-{field}")
                label = QLabel(label_text)
                label.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:700;")
                form.addRow(label, editor)
                editors[field] = editor
            card_layout.addLayout(form)
            self.persona_editors[definition["id"]] = editors
            grid.addWidget(card, index // 2, index % 2)
        scroll.setWidget(body)
        persona_layout.addWidget(scroll, 1)

        actions = QHBoxLayout()
        self.persona_settings_status = QLabel("저장된 기준정보를 불러왔습니다.")
        self.persona_settings_status.setStyleSheet(f"color:{MUTED};font-size:11px;")
        actions.addWidget(self.persona_settings_status, 1)
        reset_button = QPushButton("기본값 불러오기")
        reset_button.setIcon(qta.icon("fa5s.undo", color=INK))
        reset_button.clicked.connect(self._reset_persona_settings_form)
        save_button = QPushButton("기준정보 저장")
        save_button.setObjectName("primary-button")
        save_button.setIcon(qta.icon("fa5s.save", color="white"))
        save_button.clicked.connect(self._save_persona_settings)
        actions.addWidget(reset_button)
        actions.addWidget(save_button)
        persona_layout.addLayout(actions)
        self.master_data_tabs.addTab(persona_tab, "페르소나 설정")
        page_layout.addWidget(self.master_data_tabs, 1)
        return page

    def _build_user_preference_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(12)

        scroll = QScrollArea()
        scroll.setObjectName("user-preference-scroll")
        scroll.setWidgetResizable(True)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.preference_button_groups = []
        self.preference_buttons = {}
        profile = self.runtime.service.get_user_preference_profile()
        saved_answers = profile.get("answers") or []
        for index, question in enumerate(USER_PREFERENCE_QUESTIONS):
            card = self._card(name=f"preference-question-{question['id']}")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 14, 16, 14)
            question_label = QLabel(f"{index + 1}. {question['text']}")
            question_label.setWordWrap(True)
            question_label.setStyleSheet(f"font-size:13px;font-weight:800;color:{INK};")
            card_layout.addWidget(question_label)
            group = QButtonGroup(card)
            group.setExclusive(False)
            self.preference_button_groups.append(group)
            for option in question["options"]:
                button = QCheckBox(option["text"])
                button.setProperty("persona-id", option["persona_id"])
                button.setStyleSheet(f"color:{INK};font-size:11px;padding:2px;")
                group.addButton(button)
                card_layout.addWidget(button)
                self.preference_buttons[(index, option["persona_id"])] = button
                saved = saved_answers[index] if index < len(saved_answers) else []
                saved = saved if isinstance(saved, list) else [saved]
                if option["persona_id"] in saved:
                    button.setChecked(True)
            grid.addWidget(card, index // 2, index % 2)
        scroll.setWidget(body)
        layout.addWidget(scroll, 3)

        result_card = self._card(name="preference-ranking-card")
        result_card.setMinimumWidth(255)
        result_card.setMaximumWidth(310)
        result_layout = QVBoxLayout(result_card)
        result_layout.setContentsMargins(18, 18, 18, 18)
        heading = QLabel("기획 성향 우선순위")
        heading.setStyleSheet(f"font-size:17px;font-weight:800;color:{INK};")
        result_layout.addWidget(heading)
        helper = QLabel("질문마다 여러 답을 체크할 수 있습니다. 선택 횟수로 순위를 계산하며 동점이면 뒤쪽 질문의 선택을 우선합니다.")
        helper.setWordWrap(True)
        helper.setProperty("class", "muted")
        result_layout.addWidget(helper)
        self.preference_ranking_labels = []
        for rank in range(1, 5):
            label = QLabel(f"{rank}순위 · 진단 전")
            label.setWordWrap(True)
            label.setStyleSheet(
                f"background:{GREEN_SOFT};color:{GREEN_DARK};padding:10px;border-radius:8px;font-weight:800;"
            )
            result_layout.addWidget(label)
            self.preference_ranking_labels.append(label)
        result_layout.addStretch()
        self.preference_settings_status = QLabel("6개 질문에 답한 뒤 결과를 적용하세요.")
        self.preference_settings_status.setWordWrap(True)
        self.preference_settings_status.setProperty("class", "muted")
        result_layout.addWidget(self.preference_settings_status)
        apply_button = QPushButton("진단 결과 적용")
        apply_button.setObjectName("preference-apply-button")
        apply_button.setIcon(qta.icon("fa5s.check", color="white"))
        apply_button.setStyleSheet(f"background:{GREEN};color:white;border:none;")
        apply_button.clicked.connect(self._save_user_preference_settings)
        result_layout.addWidget(apply_button)
        layout.addWidget(result_card, 1)
        self._render_user_preference_ranking(profile)
        return tab

    def _render_user_preference_ranking(self, profile):
        definitions = {item["id"]: item for item in self.runtime.service.get_persona_definitions()}
        for index, ranking in enumerate(profile["ranking"]):
            definition = definitions[ranking["persona_id"]]
            score = f" · {ranking['score']}점" if profile.get("completed") else ""
            self.preference_ranking_labels[index].setText(
                f"{index + 1}순위 · {definition['title']} ({definition['type']}){score}"
            )

    def _save_user_preference_settings(self):
        answers = []
        for group in self.preference_button_groups:
            selected = [
                button.property("persona-id")
                for button in group.buttons()
                if button.isChecked()
            ]
            if not selected:
                self.preference_settings_status.setText("저장 실패 · 6개 질문에 모두 답해 주세요.")
                self.preference_settings_status.setStyleSheet("color:#A52819;font-size:11px;font-weight:800;")
                return
            answers.append(selected)
        profile = self.runtime.service.save_user_preference_answers(answers)
        self._render_user_preference_ranking(profile)
        self.preference_settings_status.setText("저장 완료 · 다음 브리핑과 추천부터 우선순위를 적용합니다.")
        self.preference_settings_status.setStyleSheet(f"color:{GREEN};font-size:11px;font-weight:800;")
        self.refresh_state()

    def _persona_settings_from_form(self):
        by_id = {item["id"]: item for item in self.runtime.service.get_persona_definitions()}
        result = []
        for persona_id, editors in self.persona_editors.items():
            item = dict(by_id[persona_id])
            for field, editor in editors.items():
                if field == "id":
                    continue
                text = editor.toPlainText().strip() if isinstance(editor, QTextEdit) else editor.text().strip()
                item[field] = [part.strip() for part in text.splitlines()] if field == "steps" else text
            result.append(item)
        return result

    def _save_persona_settings(self):
        try:
            self.runtime.service.save_persona_definitions(self._persona_settings_from_form())
        except ValueError as error:
            self.persona_settings_status.setText(f"저장 실패 · {error}")
            self.persona_settings_status.setStyleSheet("color:#A52819;font-size:11px;font-weight:800;")
            return
        self.persona_settings_status.setText("저장 완료 · 다음 브리핑 조회부터 적용됩니다.")
        self.persona_settings_status.setStyleSheet(f"color:{GREEN};font-size:11px;font-weight:800;")

    def _reset_persona_settings_form(self):
        for definition in default_persona_definitions():
            editors = self.persona_editors[definition["id"]]
            for field, editor in editors.items():
                if field == "id":
                    continue
                if isinstance(editor, QTextEdit):
                    editor.setPlainText("\n".join(definition[field]))
                else:
                    editor.setText(definition[field])
        self.persona_settings_status.setText("기본값을 불러왔습니다. 저장 버튼을 눌러 적용하세요.")
        self.persona_settings_status.setStyleSheet(f"color:{MUTED};font-size:11px;")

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


    def _append_message(self, role: str, text: str):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setMaximumWidth(650)
        if role == "user":
            label.setStyleSheet(f"background:{GREEN};color:white;padding:11px 14px;border-radius:11px;font-size:12px;")
            alignment = Qt.AlignRight
        else:
            label.setStyleSheet(f"background:{GREEN_SOFT};color:{INK};padding:11px 14px;border-radius:11px;font-size:12px;")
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
                f"QFrame{{background:{SURFACE};border:1px solid {BORDER};border-radius:12px;}}"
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
            title = QLabel(f"{persona.get('rank', index + 1)}순위 · {persona['title']} · {persona['type']}")
            title.setStyleSheet(f"font-size:13px;font-weight:800;color:{INK};")
            header.addWidget(icon)
            header.addWidget(title, 1)
            card_layout.addLayout(header)
            focus = QLabel(f"{persona['thinking']} · {persona['criterion']}")
            focus.setWordWrap(True)
            focus.setStyleSheet(f"font-size:10px;font-weight:700;color:{persona['accent']};")
            card_layout.addWidget(focus)
            question = QLabel(persona["question"])
            question.setWordWrap(True)
            question.setStyleSheet(f"font-size:10px;font-weight:700;color:{INK};")
            card_layout.addWidget(question)
            answer = QLabel(persona["answer"])
            answer.setWordWrap(True)
            answer.setStyleSheet(f"font-size:11px;line-height:1.45;color:{MUTED};")
            card_layout.addWidget(answer)
            grid.addWidget(card, index // 2, index % 2)
        self.chat_messages.addWidget(panel)
        return panel

    def _render_approval_recommendations(self, briefing):
        payload = briefing.get("payload", {})
        ambiguous = ambiguous_festival_names(payload.get("festivals") or [])
        ranked = rank_festival_recommendations(
            payload.get("festivals") or [],
            payload.get("news") or [],
            self.runtime.service.get_user_preference_profile(),
        )
        self.current_recommendations = ranked["recommended"]
        self.current_other_recommendations = ranked["other_results"]
        selected_names = payload.get("selected_festival_names") or []
        if not selected_names and payload.get("selected_festival_name"):
            selected_names = [payload["selected_festival_name"]]
        selected_names = [name for name in selected_names if name not in ambiguous]
        self._syncing_recommendation_selection = True
        for checkbox in self.recommendation_radios:
            checkbox.setChecked(False)
        for index in range(4):
            if index < len(self.current_recommendations):
                item = self.current_recommendations[index]
                festival = item["festival"]
                start = festival.get("start_date") or "기간 미정"
                end = festival.get("end_date") or ""
                period = f"{start} ~ {end}" if end else start
                location = festival.get("venue") or festival.get("address") or "장소 정보 없음"
                self.recommendation_name_labels[index].setText(festival.get("name") or "이름 없는 축제")
                self.recommendation_meta_labels[index].setText(f"{period} · {location}")
                self.recommendation_reason_labels[index].setText(item["reason"])
                unique = str(festival.get("name") or "").strip() not in ambiguous
                self.recommendation_radios[index].setEnabled(briefing.get("status") == "pending" and unique)
                self.recommendation_radios[index].setToolTip("" if unique else "동명 축제는 승인 후보를 구분할 수 없습니다.")
                self.recommendation_radios[index].setChecked(festival.get("name") in selected_names)
            else:
                self.recommendation_name_labels[index].setText("후보 없음")
                self.recommendation_meta_labels[index].setText("검색 결과가 부족합니다.")
                self.recommendation_reason_labels[index].setText("추가 축제 수집 후 비교할 수 있습니다.")
                self.recommendation_radios[index].setEnabled(False)
        self.other_results_table.setRowCount(len(self.current_other_recommendations))
        self.other_recommendation_checks = []
        for row, item in enumerate(self.current_other_recommendations):
            festival = item["festival"]
            name = str(festival.get("name") or "이름 없는 축제")
            checkbox = QCheckBox(name)
            checkbox.setChecked(name in selected_names)
            checkbox.setEnabled(briefing.get("status") == "pending" and name.strip() not in ambiguous)
            if name.strip() in ambiguous:
                checkbox.setToolTip("동명 축제는 승인 후보를 구분할 수 없습니다.")
            checkbox.toggled.connect(self._select_other_recommendation)
            self.other_results_table.setCellWidget(row, 0, checkbox)
            self.other_results_table.setItem(
                row, 1, QTableWidgetItem(str(festival.get("venue") or festival.get("address") or "정보 없음"))
            )
            start = festival.get("start_date") or "미정"
            end = festival.get("end_date") or "미정"
            self.other_results_table.setItem(row, 2, QTableWidgetItem(f"{start} ~ {end}"))
            self.other_recommendation_checks.append(checkbox)
        self._syncing_recommendation_selection = False
        selected_items = [
            item
            for item in self.current_recommendations + self.current_other_recommendations
            if item["festival"].get("name") in selected_names
        ]
        if selected_items:
            self._render_selected_festival_report(selected_items, payload.get("news") or [])
        else:
            self.selected_festival_report.setHtml(
                f'<p style="color:{MUTED};">추천 후보나 그 외 검색 결과에서 승인할 축제를 체크해 주세요.</p>'
            )

    def _select_recommendation(self, _index):
        if getattr(self, "_syncing_recommendation_selection", False):
            return
        self._persist_recommendation_selection()

    def _select_other_recommendation(self, _checked=False):
        if getattr(self, "_syncing_recommendation_selection", False):
            return
        self._persist_recommendation_selection()

    def _other_result_clicked(self, row, _column):
        checks = getattr(self, "other_recommendation_checks", [])
        if 0 <= row < len(checks):
            if checks[row].isEnabled() and not checks[row].isChecked():
                checks[row].setChecked(True)
            elif checks[row].isChecked():
                self._persist_recommendation_selection()

    def _persist_recommendation_selection(self):
        if not self.current_briefing:
            return
        selected_names = [
            item["festival"].get("name")
            for index, item in enumerate(self.current_recommendations)
            if index < len(self.recommendation_radios) and self.recommendation_radios[index].isChecked()
        ]
        selected_names.extend(
            item["festival"].get("name")
            for index, item in enumerate(getattr(self, "current_other_recommendations", []))
            if index < len(getattr(self, "other_recommendation_checks", []))
            and self.other_recommendation_checks[index].isChecked()
        )
        selected_names = [name for name in selected_names if name]
        try:
            self.current_briefing = self.runtime.service.set_briefing_festival_selection(
                self.current_briefing["id"], selected_names
            )
        except ValueError as error:
            self.approval_status.setText(f"선택 실패 · {error}")
            return
        all_items = self.current_recommendations + getattr(self, "current_other_recommendations", [])
        selected_items = [item for item in all_items if item["festival"].get("name") in selected_names]
        if selected_items:
            self._render_selected_festival_report(
                selected_items, self.current_briefing.get("payload", {}).get("news") or []
            )
            self.approval_status.setText(
                f"{len(selected_items)}개 선택 완료 · 연결된 기사·공문·공지 원문을 확인한 뒤 승인하세요"
            )
        else:
            self.selected_festival_report.setHtml(
                f'<p style="color:{MUTED};">추천 후보나 그 외 검색 결과에서 승인할 축제를 체크해 주세요.</p>'
            )
            self.approval_status.setText("축제 선택 필요 · 하나 이상 체크해 주세요")
        self.approve_button.setEnabled(bool(selected_items))

    def _render_selected_festival_report(self, items, news):
        sections = []
        for item in items:
            festival = item["festival"]
            name = str(festival.get("name") or "이름 없는 축제")
            start = festival.get("start_date") or "미정"
            end = festival.get("end_date") or "미정"
            venue = festival.get("venue") or festival.get("address") or "정보 없음"
            organizer = festival.get("organizer") or "정보 없음"
            description = festival.get("description") or "정보 없음"
            sources = []
            source_url = str(festival.get("source_url") or "")
            if source_url.startswith(("https://", "http://")):
                sources.append(
                    f'<li><a href="{escape(source_url)}">공식 공지·공문·안내 원문 열기</a></li>'
                )
            for document in festival.get("documents") or []:
                document_url = str(document.get("url") or document.get("link") or "")
                if document_url.startswith(("https://", "http://")):
                    document_title = escape(str(document.get("title") or document.get("type") or "관련 원문"))
                    sources.append(f'<li><a href="{escape(document_url)}">{document_title}</a></li>')
            related_rows = []
            for article in news:
                ids = article.get("related_festival_ids") or []
                if isinstance(ids, (str, int)):
                    ids = [ids]
                if ids and str(festival.get("festival_id") or festival.get("id") or "") not in set(map(str, ids)):
                    continue
                related = article.get("related_festivals") or []
                if isinstance(related, str):
                    related = [related]
                normalized_name = name.replace(" ", "")
                normalized_title = str(article.get("title") or "").replace(" ", "")
                if not ids and name not in related and normalized_name not in normalized_title:
                    continue
                title = escape(str(article.get("title") or "제목 없는 자료"))
                link = str(article.get("link") or article.get("url") or "")
                kind = escape(str(article.get("document_type") or article.get("type") or "기사"))
                headline = f'<a href="{escape(link)}">{title}</a>' if link.startswith(("https://", "http://")) else title
                related_rows.append(
                    f"<li><b>{kind}</b> · {headline} · {escape(str(article.get('source') or '출처 정보 없음'))}</li>"
                )
            sources_html = "".join(sources) or "<li>공식 원문 URL 정보 없음</li>"
            related_html = "".join(related_rows) or "<li>직접 연결된 기사·공문·공지 없음</li>"
            note = escape(str(festival.get("planning_note") or ""))
            planning_html = f"<p><b>기획 반영 제안</b> {note}</p>" if note else ""
            sections.append(
                f"<h3>{escape(name)}</h3>"
                f"<p><b>기간</b> {escape(str(start))} ~ {escape(str(end))}<br>"
                f"<b>장소</b> {escape(str(venue))}<br><b>주최</b> {escape(str(organizer))}<br>"
                f"<b>내용</b> {escape(str(description))}</p>"
                f"<p><b>추천 근거</b> {escape(item['reason'])}</p>"
                f"{planning_html}"
                f"<p><b>공식 공문·공지·안내</b></p><ul>{sources_html}</ul>"
                f"<p><b>관련 기사·수집 원문</b></p><ul>{related_html}</ul>"
            )
        self.selected_festival_report.setHtml("<hr>".join(sections))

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
        self.snapshot_title.setText(briefing["title"])
        verified_at = payload.get("verified_at")
        summary = briefing["summary"]
        if verified_at:
            summary += f" 공식 발표 및 기사 확인: {verified_at[:16].replace('T', ' ')} KST."
        if payload.get("source_errors"):
            summary += " 일부 자료를 수집하지 못했습니다. 누락을 0건으로 해석하지 마세요."
        self.snapshot_summary.setText(summary)
        is_demo = payload.get("data_mode") == "demo"
        self.data_mode_badge.setVisible(is_demo)
        news = payload.get("news", [])
        festivals = payload.get("festivals", [])
        forecast = payload.get("forecast", {})
        demand_range = forecast.get("range") or [0, 0]
        point = forecast.get("point", 0)
        capacity = forecast.get("capacity", 0)
        analogs = payload.get("analogs", [])
        usable_analogs = usable_program_analogs(analogs)
        actual_values = [item["program_attendance"] for item in usable_analogs]
        values = [demand_range[0], point, demand_range[1], capacity]

        request = payload.get("request", {})
        self.approval_kpi_news.value_label.setText(str(len(news)))
        self.approval_kpi_festivals.value_label.setText(str(len(festivals)))
        self.approval_kpi_actuals.value_label.setText(str(len(usable_analogs)))
        self.approval_kpi_capacity.value_label.setText(f"{capacity}명" if capacity else "미정")
        self.approval_demand_visual.set_values(*values, actual_values=actual_values)
        self.approval_evidence_visual.set_counts(len(news), len(festivals), len(usable_analogs))
        purpose = request.get("event_purpose") or request.get("theme") or "미정"
        participant_min = request.get("participant_min")
        participant_max = request.get("participant_max")
        participant_text = (
            f"{participant_min:,}~{participant_max:,}명"
            if participant_min is not None and participant_max is not None
            else (f"정원 {capacity:,}명" if capacity else "미정")
        )
        budget_min = request.get("budget_min")
        budget_max = request.get("budget_max")
        budget_text = (
            f"{budget_min:,}~{budget_max:,}원"
            if budget_min is not None and budget_max is not None
            else (f"{int(request['budget']):,}원" if request.get("budget") is not None else "미정")
        )
        period_text = request.get("event_period") or "미정"
        self.approval_condition_summary.setText(
            f"목적 · {purpose}\n참여인원 · {participant_text}\n예산 · {budget_text}\n기간 · {period_text}"
        )
        self._populate_news(news, self.approval_news_table)
        self._populate_festivals(festivals, self.approval_festival_table)
        self._render_approval_recommendations(briefing)
        jump = getattr(self, "calendar_briefing_id", None) != briefing["id"]
        self.calendar_briefing_id = briefing["id"]
        self.calendar_briefings = briefings
        self._apply_calendar_scope(jump=jump)
        approved = briefing.get("status") == "approved"
        self._update_pipeline(approved, has_briefing=True)
        selected_names = payload.get("selected_festival_names") or []
        if not selected_names and payload.get("selected_festival_name"):
            selected_names = [payload["selected_festival_name"]]
        ambiguous = ambiguous_festival_names(festivals)
        selection_ready = (len(festivals) <= 1 or bool(selected_names)) and not ambiguous.intersection(selected_names)
        no_evidence = missing_collection_evidence(payload)
        self.approve_button.setEnabled(not approved and selection_ready and not no_evidence)
        self.create_plan_button.setEnabled(approved and not no_evidence)
        if no_evidence:
            self.approval_status.setText("자료 수집 실패 · 다시 검색해 주세요")
            self.plan_gate_status.setText("검토 근거가 없어 기획서를 생성할 수 없습니다")
        elif approved:
            approval = f"승인 완료 · {briefing.get('approved_by', '')} · {briefing.get('approved_at', '')}"
            if is_demo:
                approval = "시연용 데이터 · " + approval
            self.approval_status.setText(approval)
            self.plan_gate_status.setText(approval)
        else:
            prefix = "시연용 데이터 · " if is_demo else ""
            if len(festivals) > 1 and not selected_names:
                self.approval_status.setText(prefix + "축제 선택 필요 · 하나 이상 체크해 주세요")
            else:
                self.approval_status.setText(prefix + "검토 대기 · 담당자 승인이 필요합니다")
            self.plan_gate_status.setText(prefix + "브리핑 검토 대기 · 승인 전에는 기획서를 생성할 수 없습니다")
        self._populate_plans(plans)

    def _clear_state(self):
        self.snapshot_title.setText("브리핑 없음")
        self.snapshot_summary.setText("브리핑을 실행하면 핵심 지표와 수요 범위가 표시됩니다.")
        self.approval_demand_visual.set_values(0, 0, 0, 0)
        self.approval_evidence_visual.set_counts(0, 0, 0)
        for card in (
            self.approval_kpi_news,
            self.approval_kpi_festivals,
            self.approval_kpi_actuals,
            self.approval_kpi_capacity,
        ):
            card.value_label.setText("–")
        self.approval_condition_summary.setText("행사 조건 정보 없음")
        self._populate_news([], self.approval_news_table)
        self._populate_festivals([], self.approval_festival_table)
        self._populate_festivals([], self.other_results_table)
        self.current_recommendations = []
        for index in range(4):
            self.recommendation_name_labels[index].setText("후보 없음")
            self.recommendation_meta_labels[index].setText("검색 결과가 부족합니다.")
            self.recommendation_reason_labels[index].setText("추가 축제 수집 후 비교할 수 있습니다.")
            self.recommendation_radios[index].setEnabled(False)
        self.selected_festival_report.setHtml(f'<p style="color:{MUTED};">브리핑을 먼저 생성해 주세요.</p>')

        self._update_pipeline(False, has_briefing=False)
        self.approve_button.setEnabled(False)
        self.create_plan_button.setEnabled(False)
        self.calendar_news = []
        self.calendar_briefings = []
        self.calendar_news_by_row = {}
        self.calendar_ambiguous_rows = set()
        self.calendar_ambiguous_names = set()
        self.calendar_briefing_id = None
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
            <span style="font-size:10px;letter-spacing:2px;color:{ON_NAVY_MUTED};">4SIGHT APPROVED PLANNING REPORT</span><br>
            <span style="font-size:27px;font-weight:700;">{escape(plan.get('title', '4Sight 표준 축제기획서'))}</span><br><br>
            <span style="font-size:11px;color:{ON_NAVY_TEXT};">문서번호 {field('문서번호')} · 승인자 {field('승인자')} · {field('승인 시각')}</span>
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
        <table width="100%" cellspacing="0" cellpadding="8" style="background:{CANVAS};">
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

    def _populate_news(self, rows, table=None):
        table = table or self.news_table
        table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            table.setItem(row, 0, QTableWidgetItem(item.get("title", "")))
            table.setItem(row, 1, QTableWidgetItem(item.get("source", "")))

    def _populate_festivals(self, rows, table=None):
        table = table or self.festival_table
        table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            table.setItem(row, 0, QTableWidgetItem(item.get("name", "")))
            table.setItem(row, 1, QTableWidgetItem(item.get("venue", item.get("address", ""))))
            start = item.get("start_date") or ""
            end = item.get("end_date") or ""
            period = f"{start} ~ {end}" if start and end else start or end
            table.setItem(row, 2, QTableWidgetItem(item.get("reference_date") or period))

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
        self.navigation.setCurrentIndex(2)
        self.refresh_state()

    def run_morning_async(self):
        self.run_button.setEnabled(False)
        self.run_button.setText("검색·분석 중…")
        event_conditions = self._collect_event_conditions()
        worker = FunctionWorker(lambda: self.runtime.run_morning(event_conditions))
        worker.signals.completed.connect(self._morning_completed)
        worker.signals.failed.connect(self._morning_failed)
        self.thread_pool.start(worker)

    def _morning_completed(self, result):
        self.run_button.setEnabled(True)
        self.run_button.setText("검색·분석")
        self.calendar_widget.reset_filters()
        self.calendar_widget.scope_choice.setCurrentIndex(0)
        self.calendar_widget.calendar_button.click()
        self.refresh_state()
        self.navigation.setCurrentIndex(1)
        self.festival_tabs.setCurrentIndex(0)
        self._append_message("agent", result.get("summary", "새 브리핑을 생성했습니다."))

    def _morning_failed(self, message: str):
        self.run_button.setEnabled(True)
        self.run_button.setText("검색·분석")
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
    QApplication.setWindowIcon(QIcon(str(BRAND_DIR / "4sight.svg")))
    runtime = Runtime(get_data_dir() / "data" / "foursight.db")
    if not runtime.ensure_verified_snapshot():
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
