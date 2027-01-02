import calendar
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

import qtawesome as qta
from PySide6.QtCore import QDate, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QSizePolicy, QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from .desktop_theme import ACCENT, BORDER, INK, MUTED, NAVY, SOFT, SURFACE
from .paths import package_root

CAL_BLUE = "#174FE0"
CAL_LOAD = ("#F8FAFE", "#EDF3FF", "#E1EBFF", "#CEDFFF")
EVENT_TONES = ("#FFC9BB", "#BCEACF", "#E4CCFA", "#FFE18A", "#BDDCF9")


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
    raw_end = festival.get("end_date")
    end = parse_festival_date(raw_end) if raw_end else start
    if not start or not end or end < start:
        return None
    return start, end


def festival_location_label(row):
    parts = dict.fromkeys(str(row.get(field) or "").strip() for field in ("address", "venue"))
    return " · ".join(part for part in parts if part) or "장소 정보 없음"


def festival_display_name(row):
    name = str(row.get("name") or "이름 없는 축제")
    ids = dict.fromkeys(str(row.get(field) or "").strip() for field in ("id", "festival_id"))
    identifiers = " / ".join(value for value in ids if value)
    return f"{name} · ID: {identifiers}" if identifiers else name


class FestivalCalendarWidget(QWidget):
    """Explore dated rows from the selected data scope; never approve implicitly."""

    festival_selected = Signal(object)
    results_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_month = date.today().replace(day=1)
        self.selected_period = None
        self.festivals: List[Dict[str, Any]] = []
        self.visible_festivals: List[Dict[str, Any]] = []
        self.unscheduled_festivals: List[Dict[str, Any]] = []
        self.result_rows: List[Dict[str, Any]] = []
        self.overlap_days = 0
        self.day_cells: List[QFrame] = []
        self._build()
        self._render()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        self.filters = QFrame()
        self.filters.setProperty("class", "card")
        filters = QHBoxLayout(self.filters)
        filters.setContentsMargins(10, 6, 10, 6)
        self.query = QLineEdit()
        self.query.setPlaceholderText("축제명·장소 검색")
        self.query.setClearButtonEnabled(True)
        self.query.addAction(qta.icon("fa5s.search", color=MUTED), QLineEdit.ActionPosition.LeadingPosition)
        self.query.setStyleSheet(f"QLineEdit{{background:white;border:1px solid {BORDER};border-radius:8px;min-height:36px;font-size:14px;}}")
        filters.addWidget(self.query, 2)
        self.region_choice = QComboBox()
        self.region_choice.setAccessibleName("지역 필터")
        filters.addWidget(self.region_choice, 1)
        self.timing_choice = QComboBox()
        self.timing_choice.setAccessibleName("개최 시기 필터")
        for label, key in (("전체 시기", "all"), ("과거 개최", "past"), ("개최 중", "current"), ("개최 예정", "future")):
            self.timing_choice.addItem(label, key)
        filters.addWidget(self.timing_choice, 1)
        self.scope_choice = QComboBox()
        self.scope_choice.setAccessibleName("검색 자료 범위")
        self.scope_choice.addItems(["현재 브리핑", "과거 수집 자료"])
        filters.addWidget(self.scope_choice, 1)
        reset = QPushButton("초기화")
        reset.setIcon(qta.icon("fa5s.undo", color=INK))
        reset.clicked.connect(self.reset_filters)
        filters.addWidget(reset)
        self.region_choice.addItem("전체 지역", "")
        for combo in (self.region_choice, self.timing_choice, self.scope_choice):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)
            combo.setStyleSheet(self._combo_style(27))
        self.query.textChanged.connect(self._jump_to_match)
        self.region_choice.currentIndexChanged.connect(self._jump_to_match)
        self.timing_choice.currentIndexChanged.connect(self._jump_to_match)

        self.controls_bar = QFrame()
        controls = QHBoxLayout(self.controls_bar)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(5)
        self.year_choice = QComboBox()
        self.year_choice.setAccessibleName("연도")
        self.year_choice.setMinimumWidth(76)
        self.month_choice = QComboBox()
        self.month_choice.setAccessibleName("월")
        self.month_choice.setMinimumWidth(57)
        for choice in (self.year_choice, self.month_choice):
            choice.setStyleSheet(self._combo_style(24))
        for month in range(1, 13):
            self.month_choice.addItem(f"{month}월", month)
        self.month_label = QLabel(self)
        self.month_label.hide()
        self._sync_choices()
        self.year_choice.currentIndexChanged.connect(self._choose_month)
        self.month_choice.currentIndexChanged.connect(self._choose_month)
        previous = QPushButton("‹")
        previous.setAccessibleName("이전 달")
        previous.setToolTip("이전 달")
        previous.clicked.connect(lambda: self.change_month(-1))
        controls.addWidget(previous)
        controls.addWidget(self.year_choice)
        controls.addWidget(self.month_choice)
        following = QPushButton("›")
        following.setAccessibleName("다음 달")
        following.setToolTip("다음 달")
        for arrow in (previous, following):
            arrow.setFixedWidth(31)
            arrow.setStyleSheet(f"QPushButton{{padding:0;color:{INK};font-size:21px;font-weight:700;}}")
        following.clicked.connect(lambda: self.change_month(1))
        controls.addWidget(following)
        today = QPushButton("오늘")
        today.clicked.connect(self.go_to_today)
        controls.addWidget(today)
        self.period_button = QPushButton("기간 선택")
        self.period_button.setIcon(qta.icon("fa5s.calendar-alt", color=CAL_BLUE))
        self.period_button.setStyleSheet(f"QPushButton{{background:#EDF3FF;color:{CAL_BLUE};border:1px solid {CAL_BLUE};font-weight:800;padding:0 8px;}}")
        self.period_button.clicked.connect(self._choose_period)
        controls.addWidget(self.period_button)
        controls.addStretch()
        modes = QButtonGroup(self)
        self.calendar_button = QPushButton("캘린더")
        self.list_button = QPushButton("목록")
        self.calendar_button.setIcon(qta.icon("fa5s.calendar-alt", color=INK, color_on=SURFACE))
        self.list_button.setIcon(qta.icon("fa5s.list-ul", color=INK, color_on=SURFACE))
        for index, button in enumerate((self.calendar_button, self.list_button)):
            button.setCheckable(True)
            button.setStyleSheet(f"QPushButton:checked{{background:{NAVY};color:{SURFACE};}}")
            modes.addButton(button, index)
            controls.addWidget(button)
        self.calendar_button.setChecked(True)
        outer.addWidget(self.controls_bar)

        self.views = QStackedWidget()
        grid_page = QWidget()
        self.grid = QGridLayout(grid_page)
        grid_page.setStyleSheet("QWidget#month-grid{background:#CED8EA;border-radius:7px;}")
        grid_page.setObjectName("month-grid")
        self.grid.setContentsMargins(1, 1, 1, 1)
        self.grid.setSpacing(1)
        for column in range(7):
            self.grid.setColumnStretch(column, 1)
        self.results_list = QListWidget()
        self.results_list.setStyleSheet(f"QListWidget{{background:{SURFACE};border:1px solid {BORDER};border-radius:6px;color:{INK};}} QListWidget::item{{padding:7px;}} QListWidget::item:selected{{background:{SOFT};color:{INK};}}")
        self.results_list.setAccessibleName("축제 결과 목록")
        self.results_list.itemClicked.connect(self._select_list_row)
        self.results_list.itemActivated.connect(self._select_list_row)
        self.views.addWidget(grid_page)
        self.views.addWidget(self.results_list)
        modes.idClicked.connect(self.views.setCurrentIndex)
        outer.addWidget(self.views, 1)
        legend = QHBoxLayout()
        legend.addWidget(QLabel("일별 축제 수"))
        for label, fill in zip(("1건", "2건", "3건 이상"), CAL_LOAD[1:]):
            swatch = QLabel()
            swatch.setFixedSize(13, 13)
            swatch.setStyleSheet(f"background:{fill};border:1px solid #CCD8EE;border-radius:4px;")
            legend.addWidget(swatch)
            legend.addWidget(QLabel(label))
        legend.addStretch()
        outer.addLayout(legend)
        self.unscheduled_label = QLabel()
        self.unscheduled_label.setWordWrap(True)
        self.unscheduled_label.setStyleSheet(f"color:{MUTED};font-size:10px;")
        outer.addWidget(self.unscheduled_label)

    @staticmethod
    def _combo_style(height):
        arrow = (package_root() / "resources" / "brand" / "chevron.svg").as_posix()
        return (f"QComboBox{{background:white;border:1px solid {BORDER};border-radius:7px;"
                f"padding:3px 21px 3px 7px;min-height:{height}px;color:{INK};font-size:13px;font-weight:700;}}"
                "QComboBox::drop-down{border:none;width:20px;}"
                f'QComboBox::down-arrow{{image:url("{arrow}");width:11px;height:11px;}}')

    def set_festivals(self, rows: Iterable[Dict[str, Any]], *, jump=True):
        self.festivals = [dict(row) for row in rows]
        with QSignalBlocker(self.region_choice):
            region = self.region_choice.currentData()
            self.region_choice.clear()
            self.region_choice.addItem("전체 지역", "")
            regions = sorted({self._region(row) for row in self.festivals} - {""})
            for value in regions:
                self.region_choice.addItem(value, value)
            self.region_choice.setCurrentIndex(max(0, self.region_choice.findData(region)))
        if jump:
            self.selected_period = None
            self._jump_to_match()
        else:
            self._render()

    @staticmethod
    def _region(row):
        address = str(row.get("region") or row.get("address") or "").strip()
        return address.split()[0] if address else ""

    def _matches(self, row):
        query = self.query.text().strip().casefold()
        text = " ".join(str(row.get(field) or "") for field in ("name", "address", "venue", "region"))
        region = self.region_choice.currentData()
        timing = self.timing_choice.currentData()
        if query not in text.casefold() or (region and region != self._region(row)):
            return False
        if timing == "all":
            return True
        dates = festival_date_range(row)
        if not dates:
            return False
        today = date.today()
        return ("past" if dates[1] < today else "future" if dates[0] > today else "current") == timing

    def _jump_to_match(self):
        starts = [dates[0] for row in self.festivals if self._matches(row)
                  and (dates := festival_date_range(row))]
        if starts and not self.selected_period:
            month_end = self.current_month.replace(day=calendar.monthrange(self.current_month.year, self.current_month.month)[1])
            has_current = any(self._matches(row) and (dates := festival_date_range(row))
                              and dates[0] <= month_end and dates[1] >= self.current_month for row in self.festivals)
            if not has_current:
                self.current_month = min(starts, key=lambda d: abs(d - self.current_month)).replace(day=1)
        self._render()

    def _sync_choices(self):
        year = self.current_month.year
        if self.year_choice.findData(year) < 0:
            if not self.year_choice.count():
                for value in range(1900, 2101):
                    self.year_choice.addItem(f"{value}년", value)
            if self.year_choice.findData(year) < 0:
                self.year_choice.addItem(f"{year}년", year)
        with QSignalBlocker(self.year_choice), QSignalBlocker(self.month_choice):
            self.year_choice.setCurrentIndex(self.year_choice.findData(year))
            self.month_choice.setCurrentIndex(self.month_choice.findData(self.current_month.month))

    def _choose_month(self):
        year, month = self.year_choice.currentData(), self.month_choice.currentData()
        if year and month:
            self._show_month(date(year, month, 1))

    def _show_month(self, month):
        self.current_month = month
        if self.selected_period:
            start, end = self.selected_period
            if not start.replace(day=1) <= month <= end.replace(day=1):
                self.selected_period = None
        self._render()

    def change_month(self, offset: int):
        month_index = self.current_month.year * 12 + self.current_month.month - 1 + offset
        year, zero_based_month = divmod(month_index, 12)
        if not 1 <= year <= 9999:
            return
        self._show_month(date(year, zero_based_month + 1, 1))

    def go_to_today(self):
        self.selected_period = None
        self.current_month = date.today().replace(day=1)
        self._render()

    def reset_filters(self):
        self.selected_period = None
        with QSignalBlocker(self.query), QSignalBlocker(self.region_choice), QSignalBlocker(self.timing_choice):
            self.query.clear()
            self.region_choice.setCurrentIndex(0)
            self.timing_choice.setCurrentIndex(0)
        self._jump_to_match()

    def set_period(self, start, end):
        if end < start:
            raise ValueError("종료일은 시작일보다 빠를 수 없습니다.")
        self.selected_period = start, end
        self.current_month = start.replace(day=1)
        self._render()

    def _choose_period(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("축제 조회 기간")
        form = QFormLayout(dialog)
        start, end = self.active_period
        start_editor = QDateEdit(QDate(start.year, start.month, start.day))
        end_editor = QDateEdit(QDate(end.year, end.month, end.day))
        for label, editor in (("시작일", start_editor), ("종료일", end_editor)):
            editor.setCalendarPopup(True)
            editor.setDisplayFormat("yyyy-MM-dd")
            form.addRow(label, editor)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        start_editor.dateChanged.connect(lambda value: ok.setEnabled(value <= end_editor.date()))
        end_editor.dateChanged.connect(lambda value: ok.setEnabled(start_editor.date() <= value))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            self.set_period(start_editor.date().toPython(), end_editor.date().toPython())

    @property
    def active_period(self):
        month_end = self.current_month.replace(day=calendar.monthrange(self.current_month.year, self.current_month.month)[1])
        return self.selected_period or (self.current_month, month_end)

    def _select_list_row(self, item):
        self.select_festival(item.data(Qt.ItemDataRole.UserRole))

    def select_festival(self, festival: Dict[str, Any]):
        self.festival_selected.emit(festival)

    def _clear_grid(self):
        self.day_cells = []
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget() if item else None
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _render(self):
        self._clear_grid()
        self._sync_choices()
        year, month = self.current_month.year, self.current_month.month
        self.month_label.setText(f"{year}년 {month}월")
        self.period_button.setText("기간 변경" if self.selected_period else "기간 선택")
        first, last = self.active_period
        month_last = self.current_month.replace(day=calendar.monthrange(year, month)[1])
        self.unscheduled_festivals = []
        ranges = []
        for festival in self.festivals:
            if not self._matches(festival):
                continue
            dates = festival_date_range(festival)
            if dates:
                ranges.append((festival, *dates))
            else:
                self.unscheduled_festivals.append(festival)
        ranges.sort(key=lambda row: (row[1], str(row[0].get("name") or "")))
        self.visible_festivals = [row for row, start, end in ranges if start <= month_last and end >= self.current_month]
        active = [(row, start, end) for row, start, end in ranges if start <= last and end >= first]
        self.result_rows = [row for row, _, _ in active]
        boundaries = Counter()
        for _, start, end in active:
            boundaries[max(first, start).toordinal()] += 1
            boundaries[min(last, end).toordinal() + 1] -= 1
        open_count = self.overlap_days = 0
        previous = first.toordinal()
        for boundary in sorted(boundaries):
            if open_count > 1:
                self.overlap_days += boundary - previous
            open_count += boundaries[boundary]
            previous = boundary

        self.results_list.clear()
        for row, start, end in active:
            name = festival_display_name(row)
            detail = festival_location_label(row)
            item = QListWidgetItem(f"{name}\n{start:%Y.%m.%d} – {end:%Y.%m.%d} · {detail}")
            item.setToolTip(item.text())
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.results_list.addItem(item)
        if not self.selected_period:
            for row in self.unscheduled_festivals:
                item = QListWidgetItem(f"{festival_display_name(row)} · 일정 미분류\n{festival_location_label(row)}")
                item.setToolTip(item.text())
                item.setData(Qt.ItemDataRole.UserRole, row)
                self.results_list.addItem(item)
        self.unscheduled_label.setText(f"일정 미분류 {len(self.unscheduled_festivals)}건 · 날짜 정보가 없는 결과는 목록에서 확인")

        for col, label in enumerate(("일", "월", "화", "수", "목", "금", "토")):
            day_label = QLabel(label)
            day_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            weekend = "#BB273E" if col == 0 else CAL_BLUE if col == 6 else INK
            day_label.setStyleSheet(f"background:#E8EEF9;color:{weekend};font-size:13px;font-weight:800;padding:6px;")
            self.grid.addWidget(day_label, 0, col)
        leading = (self.current_month.weekday() + 1) % 7
        today = date.today()
        weeks = (leading + month_last.day + 6) // 7
        occupied = [set() for _ in range(weeks)]
        segments = []
        for index, (festival, start, end) in enumerate(active):
            left = max(start, first, self.current_month)
            right = min(end, last, month_last)
            if right < left:
                continue
            a, b = left.day + leading - 1, right.day + leading - 1
            for week in range(a // 7, b // 7 + 1):
                head, tail = max(a, week * 7) % 7, min(b, week * 7 + 6) % 7
                columns = set(range(head, tail + 1))
                if not occupied[week] & columns:
                    occupied[week].update(columns)
                    segments.append((week, head, tail, festival, start, end, index))
        for position in range(weeks * 7):
            day_number = position - leading + 1
            day = self.current_month.replace(day=day_number) if 1 <= day_number <= month_last.day else None
            cell = QFrame()
            cell.setMinimumHeight(48)
            cell.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
            hits = [(row, start, end) for row, start, end in active if day and first <= day <= last and start <= day <= end]
            selected = bool(day and self.selected_period and first <= day <= last)
            marked = selected or day == today
            tone = "#D8E6FF" if selected else CAL_LOAD[min(len(hits), 3)] if day else "#F0F3FA"
            cell.setStyleSheet(f"QFrame{{background:{tone};border:none;}}")
            box = QVBoxLayout(cell)
            box.setContentsMargins(5, 3, 5, 2)
            box.setSpacing(1)
            if day:
                number = QToolButton()
                number.setText(str(day.day))
                number.setAccessibleName(f"{day:%Y-%m-%d} · 축제 {len(hits)}건")
                color = "#BB273E" if position % 7 == 0 else CAL_BLUE if position % 7 == 6 else INK
                number.setFixedSize(24, 23)
                number.setStyleSheet(f"border:none;border-radius:11px;background:{CAL_BLUE if marked else 'transparent'};"
                                     f"color:{SURFACE if marked else color};font-size:13px;font-weight:800;padding:0;")
                number.clicked.connect(lambda _=False, value=day: self.set_period(value, value))
                dates = QHBoxLayout()
                dates.addWidget(number)
                dates.addStretch()
                hidden = len(hits) - int(position % 7 in occupied[position // 7])
                if hidden > 0:
                    count = QToolButton()
                    count.setText(f"+{hidden}")
                    count.setAccessibleName(f"{day:%Y-%m-%d} 축제 {len(hits)}건 보기")
                    count.setStyleSheet(f"border:none;background:transparent;color:{CAL_BLUE};font-size:11px;font-weight:800;padding:0;")
                    count.clicked.connect(lambda _=False, value=day: self.set_period(value, value))
                    dates.addWidget(count)
                box.addLayout(dates)
            else:
                ordinal = self.current_month.toordinal() + day_number - 1
                if 1 <= ordinal <= date.max.toordinal():
                    outside = QLabel(str(date.fromordinal(ordinal).day))
                    outside.setStyleSheet("color:#929DB4;font-size:12px;font-weight:700;")
                    box.addWidget(outside)
            box.addStretch()
            self.grid.addWidget(cell, position // 7 + 1, position % 7)
            self.day_cells.append(cell)
        for segment in segments:
            self._add_festival_bar(*segment)
        self.results_changed.emit()

    def _add_festival_bar(self, week, head, tail, festival, start, end, index):
        chip = QToolButton()
        chip.setObjectName("festival-span")
        chip.setFixedHeight(20)
        chip.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        chip.setText(festival.get("name") or "이름 없는 축제")
        chip.setToolTip(f"{festival_display_name(festival)}\n{start} ~ {end}\n{festival_location_label(festival)}")
        fill = EVENT_TONES[index % len(EVENT_TONES)]
        chip.setStyleSheet(f"QToolButton{{background:{fill};color:{NAVY};border:none;border-radius:9px;"
                           "padding:0 4px;font-size:11px;font-weight:800;}"
                           f"QToolButton:hover{{background:{ACCENT};color:white;}}")
        chip.clicked.connect(lambda: self.select_festival(festival))
        self.grid.addWidget(chip, week + 1, head, 1, tail - head + 1, Qt.AlignmentFlag.AlignBottom)
        chip.raise_()
