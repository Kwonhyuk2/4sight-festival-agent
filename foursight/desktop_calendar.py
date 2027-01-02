import calendar
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .desktop_theme import ACCENT as GREEN, NAVY as GREEN_DARK, SOFT as GREEN_SOFT
from .desktop_theme import BORDER, CANVAS, INK, MUTED, SURFACE


def parse_festival_date(value: Any) -> Optional[date]:
    """Parse supported public-data date formats without guessing invalid dates."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not value:
        return None
    text = str(value).strip()
    for pattern in ("%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def festival_date_range(festival: Dict[str, Any]):
    start = parse_festival_date(festival.get("start_date"))
    end = parse_festival_date(festival.get("end_date")) or start
    if not start or not end or end < start:
        return None
    return start, end


class FestivalCalendarWidget(QWidget):
    """Month grid with clickable festival chips and fail-safe date parsing."""

    festival_selected = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        today = date.today()
        self.current_month = today.replace(day=1)
        self.festivals: List[Dict[str, Any]] = []
        self.visible_festivals: List[Dict[str, Any]] = []
        self.unscheduled_festivals: List[Dict[str, Any]] = []
        self.day_cells: List[QFrame] = []
        self._build()
        self._render()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        self.controls_bar = QFrame()
        self.controls_bar.setFixedHeight(46)
        self.controls_bar.setStyleSheet("QFrame { background: transparent; border: none; }")
        controls = QHBoxLayout(self.controls_bar)
        controls.setContentsMargins(0, 0, 0, 0)
        previous = QPushButton("‹  이전 달")
        previous.clicked.connect(lambda: self.change_month(-1))
        today = QPushButton("오늘")
        today.clicked.connect(self.go_to_today)
        following = QPushButton("다음 달  ›")
        following.clicked.connect(lambda: self.change_month(1))
        self.month_label = QLabel()
        self.month_label.setAlignment(Qt.AlignCenter)
        self.month_label.setStyleSheet(f"font-size:20px;font-weight:800;color:{INK};")
        controls.addWidget(previous)
        controls.addStretch()
        controls.addWidget(self.month_label)
        controls.addStretch()
        controls.addWidget(today)
        controls.addWidget(following)
        outer.addWidget(self.controls_bar)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(6)
        self.grid.setVerticalSpacing(6)
        outer.addLayout(self.grid, 1)

        self.unscheduled_label = QLabel()
        self.unscheduled_label.setWordWrap(True)
        self.unscheduled_label.setStyleSheet(f"color:{MUTED};font-size:11px;")
        outer.addWidget(self.unscheduled_label)

    def set_festivals(self, rows: Iterable[Dict[str, Any]]):
        self.festivals = [dict(row) for row in rows]
        dated = [row for row in self.festivals if self._range(row)]
        if dated:
            first_start = min(self._range(row)[0] for row in dated)
            self.current_month = first_start.replace(day=1)
        self._render()

    def change_month(self, offset: int):
        month_index = self.current_month.year * 12 + self.current_month.month - 1 + offset
        year, zero_based_month = divmod(month_index, 12)
        self.current_month = date(year, zero_based_month + 1, 1)
        self._render()

    def go_to_today(self):
        self.current_month = date.today().replace(day=1)
        self._render()

    def select_festival(self, festival: Dict[str, Any]):
        self.festival_selected.emit(festival)

    def _range(self, festival: Dict[str, Any]):
        return festival_date_range(festival)

    def _clear_grid(self):
        self.day_cells = []
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _render(self):
        self._clear_grid()
        self.month_label.setText(f"{self.current_month.year}년 {self.current_month.month}월")
        for column, weekday in enumerate(("월", "화", "수", "목", "금", "토", "일")):
            label = QLabel(weekday)
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet(
                f"color:{GREEN if column == 6 else MUTED};font-weight:750;font-size:11px;padding:4px;"
            )
            self.grid.addWidget(label, 0, column)

        _, last_day_number = calendar.monthrange(self.current_month.year, self.current_month.month)
        month_end = self.current_month.replace(day=last_day_number)
        self.visible_festivals = []
        self.unscheduled_festivals = []
        ranges = []
        for festival in self.festivals:
            festival_range = self._range(festival)
            if not festival_range:
                self.unscheduled_festivals.append(festival)
                continue
            start, end = festival_range
            ranges.append((festival, start, end))
            if start <= month_end and end >= self.current_month:
                self.visible_festivals.append(festival)

        first_cell = self.current_month - timedelta(days=self.current_month.weekday())
        for position in range(42):
            day = first_cell + timedelta(days=position)
            cell = QFrame()
            is_current = day.month == self.current_month.month
            cell.setMinimumHeight(72)
            cell.setStyleSheet(
                f"QFrame{{background:{SURFACE if is_current else CANVAS};"
                f"border:1px solid {BORDER};border-radius:8px;}}"
            )
            box = QVBoxLayout(cell)
            box.setContentsMargins(6, 5, 6, 5)
            box.setSpacing(3)
            number = QLabel(str(day.day))
            number.setStyleSheet(
                f"border:none;color:{INK if is_current else MUTED};font-size:11px;font-weight:750;"
            )
            box.addWidget(number)
            for festival, start, end in ranges:
                if start <= day <= end and is_current:
                    chip = QToolButton()
                    chip.setText(festival.get("name") or "이름 없는 축제")
                    chip.setToolTip(f"{festival.get('name', '이름 없는 축제')}\n{start.isoformat()} ~ {end.isoformat()}")
                    chip.setStyleSheet(
                        f"QToolButton{{background:{GREEN_SOFT};color:{GREEN_DARK};border:none;"
                        "border-radius:5px;padding:3px;text-align:left;font-size:9px;font-weight:700;}"
                        f"QToolButton:hover{{background:{GREEN};color:white;}}"
                    )
                    chip.clicked.connect(lambda checked=False, item=festival: self.select_festival(item))
                    box.addWidget(chip)
            box.addStretch()
            self.grid.addWidget(cell, position // 7 + 1, position % 7)
            self.day_cells.append(cell)

        if self.unscheduled_festivals:
            names = ", ".join(row.get("name", "이름 없는 축제") for row in self.unscheduled_festivals[:3])
            more = len(self.unscheduled_festivals) - 3
            suffix = f" 외 {more}건" if more > 0 else ""
            self.unscheduled_label.setText(f"일정 미분류 {len(self.unscheduled_festivals)}건 · {names}{suffix}")
        else:
            self.unscheduled_label.setText("일정 미분류 0건")
