"""Palette constants and the single application stylesheet."""

BG_BASE = "#121214"
BG_ELEVATED = "#1a1a1e"
BG_SUNKEN = "#0c0c0e"
BORDER = "#2a2a2f"
TEXT_PRIMARY = "#e8e8ea"
TEXT_SECONDARY = "#8a8a92"
TEXT_TERTIARY = "#5a5a62"
ACCENT = "#5ee0c0"
SELECTION = "#1f2a28"
DANGER = "#c0524a"
DANGER_HOVER = "#e07a70"

FONT_UI = "Inter, -apple-system, Segoe UI, sans-serif"


def build_stylesheet() -> str:
    return f"""
    QWidget {{
        background-color: {BG_BASE};
        color: {TEXT_PRIMARY};
        font-family: {FONT_UI};
        font-size: 13px;
    }}

    QLabel {{
        background-color: transparent;
    }}

    QWidget#titleBar {{
        background-color: {BG_ELEVATED};
        border-bottom: 1px solid {BORDER};
    }}

    QLineEdit, QComboBox {{
        background-color: {BG_SUNKEN};
        border: 1px solid {BORDER};
        border-radius: 8px;
        padding: 6px 10px;
        color: {TEXT_PRIMARY};
    }}

    QLineEdit:focus, QComboBox:focus {{
        border: 1px solid {ACCENT};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 20px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {BG_ELEVATED};
        border: 1px solid {BORDER};
        selection-background-color: {SELECTION};
        selection-color: {ACCENT};
        outline: 0;
    }}

    QPushButton {{
        background-color: {BG_ELEVATED};
        border: 1px solid {BORDER};
        border-radius: 8px;
        padding: 8px 16px;
        color: {TEXT_PRIMARY};
    }}

    QPushButton:hover {{
        background-color: #202024;
    }}

    QPushButton:pressed {{
        background-color: {BG_SUNKEN};
    }}

    QPushButton:disabled {{
        color: {TEXT_TERTIARY};
    }}

    QPushButton#primaryAction {{
        border: 1px solid {ACCENT};
        color: {ACCENT};
    }}

    QPushButton#destructiveAction {{
        border: 1px solid {DANGER};
        color: {DANGER};
    }}

    QLabel#secondaryLabel {{
        color: {TEXT_SECONDARY};
    }}

    QLabel#tertiaryLabel {{
        color: {TEXT_TERTIARY};
        font-size: 11px;
    }}

    QTableView {{
        background-color: {BG_SUNKEN};
        border: 1px solid {BORDER};
        border-radius: 8px;
        selection-background-color: {SELECTION};
        selection-color: {TEXT_PRIMARY};
        outline: 0;
    }}

    QTableView::item {{
        padding: 4px 8px;
        border: none;
    }}

    QHeaderView::section {{
        background-color: {BG_ELEVATED};
        color: {TEXT_SECONDARY};
        border: none;
        border-bottom: 1px solid {BORDER};
        padding: 6px 8px;
    }}

    QTableCornerButton::section {{
        background-color: {BG_ELEVATED};
        border: none;
    }}

    QListWidget {{
        background-color: {BG_SUNKEN};
        border: 1px solid {BORDER};
        border-radius: 8px;
        padding: 4px;
        outline: 0;
    }}

    QListWidget::item {{
        padding: 6px 8px;
        border-radius: 6px;
    }}

    QListWidget::item:hover:!selected {{
        background-color: {BG_ELEVATED};
    }}

    QListWidget::item:selected {{
        background-color: {SELECTION};
        color: {ACCENT};
    }}

    QScrollBar:vertical {{
        background-color: {BG_SUNKEN};
        width: 10px;
        border: none;
    }}

    QScrollBar::handle:vertical {{
        background-color: {BORDER};
        border-radius: 5px;
        min-height: 24px;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background-color: {BG_SUNKEN};
        height: 10px;
        border: none;
    }}

    QScrollBar::handle:horizontal {{
        background-color: {BORDER};
        border-radius: 5px;
        min-width: 24px;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}
    """
