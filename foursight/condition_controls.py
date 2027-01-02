import re

from PySide6.QtWidgets import (
    QCalendarWidget, QComboBox, QListView, QMenu, QSizePolicy, QStyledItemDelegate,
    QToolButton, QWidgetAction,
)

from .desktop_theme import ACCENT, BORDER, INK, NAVY, SOFT, SURFACE


class ChoiceDelegate(QStyledItemDelegate):
    def __init__(self, combo):
        super().__init__(combo)
        self.combo = combo

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        mark = "✓" if index.row() == self.combo.currentIndex() else "  "
        option.text = f"{mark}  {option.text}"


class ConditionChoice(QComboBox):
    def __init__(self, hint, options, arrow, custom_unit=None):
        super().__init__()
        self.custom_unit = custom_unit
        self.setAccessibleName(hint)
        self.setEditable(custom_unit is not None)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(0)
        self.setView(QListView())
        self.setItemDelegate(ChoiceDelegate(self))
        self.addItem(hint)
        for label, value in options:
            self.addItem(label, value)
        line_edit = self.lineEdit()
        if line_edit is not None:
            line_edit.setPlaceholderText(hint)
            line_edit.setAccessibleName(hint)
            if custom_unit != "text":
                line_edit.setMaxLength(24)
        self.reset()
        self.setStyleSheet(f'''
            QComboBox {{border:1px solid {BORDER};border-radius:6px;background:{SURFACE};
                color:{INK};min-height:38px;padding:0 23px 0 9px;combobox-popup:0;}}
            QComboBox:hover,QComboBox:focus {{border-color:{ACCENT};}}
            QComboBox::drop-down {{width:23px;border:none;}}
            QComboBox::down-arrow {{image:url("{arrow}");width:12px;height:12px;}}
            QComboBox QLineEdit {{border:none;background:transparent;min-height:0;padding:0;}}
            QListView {{background:{SURFACE};border:1px solid {BORDER};padding:4px;outline:0;}}
            QListView::item {{min-height:29px;padding:0 6px;border-radius:5px;}}
            QListView::item:selected {{background:{SOFT};color:{NAVY};}}
        ''')

    def reset(self):
        self.setCurrentIndex(0)
        if self.isEditable():
            self.clearEditText()

    def condition_value(self):
        text = self.currentText().strip()
        index = self.findText(text)
        if index >= 0:
            return self.itemData(index)
        if self.custom_unit == "text":
            return text or None
        if self.custom_unit is not None:
            won_prefix = self.custom_unit == "원" and text.startswith("₩")
            if won_prefix:
                text = text[1:].lstrip()
            match = re.fullmatch(
                r"([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3})+)\s*(만원|원|명)?",
                text,
            )
            units = (None, "원", "만원") if self.custom_unit == "원" else (None, "명")
            if won_prefix:
                units = (None, "원")
            if match and match[2] in units:
                value = int(re.sub(r"[, \u00a0\u202f]", "", match[1]))
                if match[2] == "만원":
                    value *= 10_000
                return value or None
        return None


class ConditionDate(QToolButton):
    def __init__(self, hint, arrow):
        super().__init__()
        self.hint = hint
        self.setAccessibleName(hint)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self)
        calendar = QCalendarWidget(menu)
        calendar.setGridVisible(True)
        calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        action = QWidgetAction(menu)
        action.setDefaultWidget(calendar)
        menu.addAction(action)
        menu.addAction("날짜 지우기", self.reset)
        self.setMenu(menu)
        calendar.clicked.connect(self.select_date)
        calendar.activated.connect(self.select_date)
        self.reset()
        self.setStyleSheet(f'''
            QToolButton {{border:1px solid {BORDER};border-radius:6px;background:{SURFACE};
                color:{INK};min-height:38px;padding:0 20px 0 8px;text-align:left;}}
            QToolButton:hover,QToolButton:focus {{border-color:{ACCENT};}}
            QToolButton::menu-indicator {{image:url("{arrow}");width:12px;height:12px;
                subcontrol-origin:padding;subcontrol-position:center right;right:6px;}}
        ''')

    def select_date(self, date):
        if date.isValid():
            self.value = date.toString("yyyy-MM-dd")
            self.setText(self.value)
            self.menu().close()

    def reset(self):
        self.value = None
        self.setText(self.hint)

    def condition_value(self):
        return self.value
