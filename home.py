import math
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


def _draw_sine_wave(
    painter: QPainter,
    x_start: float,
    x_end: float,
    y_center: float,
    amplitude: float,
    color: str,
    width: float = 2.8,
    cycles: float = 1.0,
):
    """Draw a smooth antialiased sine wave using QPainterPath."""
    path = QPainterPath()
    steps = 60
    span = x_end - x_start
    for i in range(steps + 1):
        frac = i / steps
        x = x_start + frac * span
        y = y_center - amplitude * math.sin(2.0 * math.pi * cycles * frac)
        if i == 0:
            path.moveTo(QPointF(x, y))
        else:
            path.lineTo(QPointF(x, y))

    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)


def create_header_sine_pixmap(width: int = 64, height: int = 44) -> QPixmap:
    """Create the top centered blue sine-wave icon with a subtle axis line."""
    dpr = 2.0
    pm = QPixmap(int(width * dpr), int(height * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # Subtle horizontal zero-axis line
    axis_pen = QPen(QColor("#93c5fd"), 2.0)
    axis_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(axis_pen)
    painter.drawLine(QPointF(8, height / 2), QPointF(width - 8, height / 2))

    # Main sine wave
    _draw_sine_wave(
        painter,
        x_start=10,
        x_end=width - 10,
        y_center=height / 2,
        amplitude=height * 0.36,
        color="#1565c0",
        width=3.2,
    )
    painter.end()
    return pm


def create_mode_badge_pixmap(mode: int, color_hex: str) -> QPixmap:
    """Create the numbered circle badge + waveform graphic for each card."""
    width, height = 104, 48
    dpr = 2.0
    pm = QPixmap(int(width * dpr), int(height * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # Numbered badge circle on the left
    circle_rect = QRectF(10, 10, 28, 28)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color_hex))
    painter.drawEllipse(circle_rect)

    painter.setPen(QColor("#ffffff"))
    badge_font = QFont("Segoe UI", 11, QFont.Weight.Bold)
    painter.setFont(badge_font)
    painter.drawText(circle_rect, Qt.AlignmentFlag.AlignCenter, str(mode))

    # Mode-specific waveform graphic on the right
    if mode == 1:
        _draw_sine_wave(
            painter, x_start=48, x_end=90, y_center=24, amplitude=15, color=color_hex, width=3.0
        )
    elif mode == 2:
        _draw_sine_wave(
            painter, x_start=48, x_end=90, y_center=16, amplitude=6.5, color=color_hex, width=2.8
        )
        _draw_sine_wave(
            painter, x_start=48, x_end=90, y_center=32, amplitude=6.5, color=color_hex, width=2.8
        )
    elif mode == 4:
        grid_rect = QRectF(48, 4, 40, 40)
        frame_pen = QPen(QColor(color_hex), 2.2)
        painter.setPen(frame_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(grid_rect, 6, 6)

        # Internal 2x2 cross dividers
        div_pen = QPen(QColor(color_hex), 1.4)
        painter.setPen(div_pen)
        painter.drawLine(QPointF(68, 4), QPointF(68, 44))
        painter.drawLine(QPointF(48, 24), QPointF(88, 24))

        # 4 miniature waves inside each quadrant
        quadrants = [
            (51.5, 64.5, 14.0),
            (71.5, 84.5, 14.0),
            (51.5, 64.5, 34.0),
            (71.5, 84.5, 34.0),
        ]
        for x0, x1, yc in quadrants:
            _draw_sine_wave(
                painter, x_start=x0, x_end=x1, y_center=yc, amplitude=3.8, color=color_hex, width=1.8
            )

    painter.end()
    return pm


class ModeSelectDialog(QDialog):
    """Startup modal dialog to pick Single, Dual, or 4-Channel mode."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_channels: int | None = None

        self.setWindowTitle("Sine Wave Generator & Live Plot — Select Mode")
        self.setWindowIcon(QIcon(create_header_sine_pixmap(32, 32)))
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setFixedSize(840, 520)

        self._init_ui()
        self._apply_styles()

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 20)
        root.setSpacing(0)

        # --- Top Header ---
        icon_label = QLabel()
        icon_label.setPixmap(create_header_sine_pixmap(64, 44))
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(icon_label)

        root.addSpacing(8)

        title_label = QLabel("Select Operation Mode")
        title_label.setObjectName("mainTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(title_label)

        root.addSpacing(4)

        subtitle_label = QLabel("Choose the channel configuration for this test session:")
        subtitle_label.setObjectName("subtitle")
        subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(subtitle_label)

        root.addSpacing(24)

        # --- Three Mode Cards ---
        cards_row = QHBoxLayout()
        cards_row.setSpacing(20)

        cards_config = [
            (
                1,
                "Single Channel",
                "Configure and monitor Channel 1 only. Full-width, high-resolution live plot view.",
                "Launch Single Channel",
                "singleBtn",
                "#1565c0",
            ),
            (
                2,
                "Dual Channel",
                "Configure and monitor Channels 1 & 2. Two stacked plots with independent durations.",
                "Launch Dual Channel",
                "dualBtn",
                "#0f8a83",
            ),
            (
                4,
                "4-Channel",
                "Configure and monitor Channels 1–4. Compact 2×2 plot grid with 'Enlarge All' pop-out view.",
                "Launch 4-Channel",
                "quadBtn",
                "#5b63e8",
            ),
        ]

        for channels, title, desc, btn_text, btn_obj_name, color_hex in cards_config:
            card = self._build_card(channels, title, desc, btn_text, btn_obj_name, color_hex)
            cards_row.addWidget(card, stretch=1)

        root.addLayout(cards_row, stretch=1)

        root.addSpacing(22)

        # --- Footer Divider & Cancel Button ---
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        root.addWidget(divider)

        root.addSpacing(14)

        footer_row = QHBoxLayout()
        footer_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("cancelBtn")
        cancel_btn.setFixedSize(96, 34)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        footer_row.addWidget(cancel_btn)

        root.addLayout(footer_row)

    def _build_card(
        self,
        channels: int,
        title: str,
        description: str,
        button_text: str,
        button_obj_name: str,
        color_hex: str,
    ) -> QFrame:
        card = QFrame()
        card.setObjectName("modeCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 24, 20, 22)
        layout.setSpacing(12)

        badge_label = QLabel()
        badge_label.setPixmap(create_mode_badge_pixmap(channels, color_hex))
        badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(badge_label)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("cardTitle")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setObjectName("cardDesc")
        desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)

        layout.addStretch()

        launch_btn = QPushButton(button_text)
        launch_btn.setObjectName(button_obj_name)
        launch_btn.setFixedHeight(40)
        launch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        launch_btn.clicked.connect(lambda: self._select_mode(channels))
        layout.addWidget(launch_btn)

        return card

    def _select_mode(self, channels: int):
        self.selected_channels = channels
        self.accept()

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #f4f5f7;
                font-family: "Segoe UI", Arial, sans-serif;
            }
            QLabel {
                background-color: transparent;
            }
            QLabel#mainTitle {
                font-size: 24px;
                font-weight: 700;
                color: #111827;
            }
            QLabel#subtitle {
                font-size: 14px;
                color: #4b5563;
            }
            QFrame#modeCard {
                background-color: #ffffff;
                border: 1px solid #d1d5db;
                border-radius: 10px;
            }
            QFrame#modeCard:hover {
                border: 1px solid #9ca3af;
            }
            QLabel#cardTitle {
                font-size: 18px;
                font-weight: 700;
                color: #111827;
            }
            QLabel#cardDesc {
                font-size: 13px;
                color: #374151;
            }
            QPushButton#singleBtn {
                background-color: #1565c0;
                color: #ffffff;
                font-size: 14px;
                font-weight: 600;
                border: none;
                border-radius: 6px;
            }
            QPushButton#singleBtn:hover {
                background-color: #0d47a1;
            }
            QPushButton#singleBtn:pressed {
                background-color: #0a3880;
            }
            QPushButton#dualBtn {
                background-color: #0f8a83;
                color: #ffffff;
                font-size: 14px;
                font-weight: 600;
                border: none;
                border-radius: 6px;
            }
            QPushButton#dualBtn:hover {
                background-color: #0c726c;
            }
            QPushButton#dualBtn:pressed {
                background-color: #095a55;
            }
            QPushButton#quadBtn {
                background-color: #5b63e8;
                color: #ffffff;
                font-size: 14px;
                font-weight: 600;
                border: none;
                border-radius: 6px;
            }
            QPushButton#quadBtn:hover {
                background-color: #4850d6;
            }
            QPushButton#quadBtn:pressed {
                background-color: #3a41b8;
            }
            QFrame#divider {
                background-color: #e5e7eb;
                border: none;
            }
            QPushButton#cancelBtn {
                background-color: #e5e7eb;
                color: #1f2937;
                font-size: 13px;
                font-weight: 500;
                border: 1px solid #d1d5db;
                border-radius: 6px;
            }
            QPushButton#cancelBtn:hover {
                background-color: #d1d5db;
            }
            QPushButton#cancelBtn:pressed {
                background-color: #c4c9d1;
            }
        """)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    dlg = ModeSelectDialog()
    if dlg.exec() == QDialog.DialogCode.Accepted:
        print(f"Selected mode: {dlg.selected_channels}-Channel")
    else:
        print("Mode selection cancelled.")
