import multiprocessing as mp
import sys

from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QComboBox,
    QPushButton,
    QMessageBox,
    QProxyStyle,
    QStyle,
)
from PySide6.QtCore import Qt

from home import ModeSelectDialog
from mil1553_controller import Mil1553Controller
from health_analog_gui import HealthCheckWindow
from sine_wave_gui import SineWaveWindow


class FusionDropdownStyle(QProxyStyle):
    """Wraps Fusion so every QComboBox opens as a compact scrollable dropdown list."""

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ComboBox_Popup:
            return 0
        return super().styleHint(hint, option, widget, returnData)


class HomeWindow(QMainWindow):
    def __init__(self, selected_channels: int = 1):
        super().__init__()
        self.selected_channels = selected_channels if selected_channels in (1, 2, 4) else 1
        self.controller = Mil1553Controller()
        self.health_window = None
        self.sine_window = None

        mode_labels = {1: "Single Channel", 2: "Dual Channel", 4: "4-Channel"}
        self.mode_label = mode_labels[self.selected_channels]
        self.setWindowTitle(f"MIL-STD-1553 Bus Tester [{self.mode_label}]")

        self._init_ui()
        self._apply_styles()
        self._update_connection_ui(False)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Top Dark Header Bar (Global Hardware Configuration) ---
        header = QFrame()
        header.setObjectName("headerBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 14, 20, 14)
        header_layout.setSpacing(14)

        title_label = QLabel(f"MIL-STD-1553 Control Hub ({self.mode_label})")
        title_label.setObjectName("headerTitle")
        header_layout.addWidget(title_label)
        header_layout.addStretch()

        header_layout.addWidget(self._header_label("Device:"))
        self.device_combo = QComboBox()
        for dev in range(4):
            self.device_combo.addItem(f"Device {dev}", dev)
        self.device_combo.setCurrentIndex(0)
        self.device_combo.setMinimumWidth(95)
        self.device_combo.setMinimumHeight(34)
        header_layout.addWidget(self.device_combo)

        header_layout.addWidget(self._header_label("RT Addr:"))
        self.rt_combo = QComboBox()
        for rt in range(31):
            self.rt_combo.addItem(str(rt), rt)
        self.rt_combo.setCurrentIndex(8)  # Default RT 8
        self.rt_combo.setMinimumWidth(80)
        self.rt_combo.setMinimumHeight(34)
        self.rt_combo.setMaxVisibleItems(10)
        self.rt_combo.view().setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        header_layout.addWidget(self.rt_combo)

        header_layout.addWidget(self._header_label("Sub-Addr:"))
        self.sa_combo = QComboBox()
        for sa in range(1, 31):
            self.sa_combo.addItem(str(sa), sa)
        self.sa_combo.setCurrentIndex(3)  # Default SA 4
        self.sa_combo.setMinimumWidth(80)
        self.sa_combo.setMinimumHeight(34)
        self.sa_combo.setMaxVisibleItems(10)
        self.sa_combo.view().setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        header_layout.addWidget(self.sa_combo)

        self.connect_btn = QPushButton("Connect")
        self.connect_btn.setObjectName("connectBtn")
        self.connect_btn.setFixedSize(115, 36)
        self.connect_btn.clicked.connect(self.connect_hardware)
        header_layout.addWidget(self.connect_btn)

        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.setObjectName("disconnectBtn")
        self.disconnect_btn.setFixedSize(115, 36)
        self.disconnect_btn.clicked.connect(self.disconnect_hardware)
        header_layout.addWidget(self.disconnect_btn)

        # Status LED + text
        self.status_led = QLabel()
        self.status_led.setFixedSize(14, 14)
        header_layout.addWidget(self.status_led)

        self.status_text = QLabel("Disconnected")
        self.status_text.setObjectName("headerStatus")
        header_layout.addWidget(self.status_text)

        root_layout.addWidget(header)

        # --- Center Workspace (Module Launchers) ---
        workspace = QWidget()
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(32, 32, 32, 32)
        workspace_layout.addStretch()

        card = QFrame()
        card.setObjectName("moduleCard")
        card.setFixedWidth(520)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(32, 28, 32, 32)
        card_layout.setSpacing(18)

        card_title = QLabel("Test Modules")
        card_title.setObjectName("cardTitle")
        card_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(card_title)

        card_subtitle = QLabel(
            f"Active Mode: {self.mode_label}. Configure the USB-1553 card above, then launch a test window below."
        )
        card_subtitle.setObjectName("cardSubtitle")
        card_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_subtitle.setWordWrap(True)
        card_layout.addWidget(card_subtitle)

        self.health_btn = QPushButton("Health Check (Analog 32-Word)")
        self.health_btn.setObjectName("moduleBtn")
        self.health_btn.setFixedHeight(52)
        self.health_btn.clicked.connect(self.open_health_check)
        card_layout.addWidget(self.health_btn)

        # Double && displays a literal "&" in Qt QPushButton labels
        self.sine_btn = QPushButton(f"Sine Wave Generator && Live Plot ({self.mode_label})")
        self.sine_btn.setObjectName("moduleBtn")
        self.sine_btn.setFixedHeight(52)
        self.sine_btn.clicked.connect(self.open_sine_wave)
        card_layout.addWidget(self.sine_btn)

        center_row = QHBoxLayout()
        center_row.addStretch()
        center_row.addWidget(card)
        center_row.addStretch()

        workspace_layout.addLayout(center_row)
        workspace_layout.addStretch()

        root_layout.addWidget(workspace, stretch=1)

    def _header_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("headerLabel")
        return lbl

    def connect_hardware(self):
        cardnum = self.device_combo.currentData()
        rt_addr = self.rt_combo.currentData()
        sub_addr = self.sa_combo.currentData()

        try:
            self.controller.connect(cardnum, rt_addr, sub_addr)
            self._update_connection_ui(True)
        except Exception as e:
            self._update_connection_ui(False)
            QMessageBox.critical(self, "Connection Error", str(e))

    def disconnect_hardware(self):
        try:
            self.controller.disconnect()
        except Exception as e:
            QMessageBox.warning(self, "Disconnect Warning", str(e))
        finally:
            self._update_connection_ui(False)

    def _update_connection_ui(self, connected: bool):
        self.device_combo.setEnabled(not connected)
        self.rt_combo.setEnabled(not connected)
        self.sa_combo.setEnabled(not connected)
        self.connect_btn.setEnabled(not connected)
        self.disconnect_btn.setEnabled(connected)

        if connected:
            self.status_led.setStyleSheet(
                "background-color: #22c55e; border-radius: 7px; border: 1px solid #15803d;"
            )
            self.status_text.setText(
                f"Connected (Dev {self.controller.cardnum}, RT {self.controller.rt_addr})"
            )
        else:
            self.status_led.setStyleSheet(
                "background-color: #ef4444; border-radius: 7px; border: 1px solid #b91c1c;"
            )
            self.status_text.setText("Disconnected")

    def open_health_check(self):
        if self.health_window is None:
            self.health_window = HealthCheckWindow(controller=self.controller)
        self.health_window.showMaximized()
        self.health_window.raise_()
        self.health_window.activateWindow()

    def open_sine_wave(self):
        if self.sine_window is None:
            self.sine_window = SineWaveWindow(
                controller=self.controller,
                channels=self.selected_channels,
            )
        self.sine_window.showMaximized()
        self.sine_window.raise_()
        self.sine_window.activateWindow()

    def closeEvent(self, event):
        if self.sine_window is not None:
            self.sine_window.close()
        if self.health_window is not None:
            self.health_window.close()
        try:
            self.controller.disconnect()
        except Exception:
            pass
        event.accept()

    def _apply_styles(self):
        # Keep QComboBox border unstyled so Fusion renders crisp native dropdown arrows
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #f3f4f6;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 15px;
                color: #111827;
            }
            QFrame#headerBar {
                background-color: #1f2937;
                border-bottom: 2px solid #111827;
            }
            QLabel#headerTitle {
                color: #ffffff;
                font-size: 19px;
                font-weight: bold;
                background-color: transparent;
            }
            QLabel#headerLabel, QLabel#headerStatus {
                color: #e5e7eb;
                font-size: 14px;
                font-weight: 500;
                background-color: transparent;
            }
            QComboBox {
                background-color: #ffffff;
                color: #111827;
                font-size: 15px;
            }
            QComboBox QAbstractItemView {
                background-color: #ffffff;
                color: #111827;
                selection-background-color: #1565c0;
                selection-color: #ffffff;
            }
            QComboBox:disabled {
                background-color: #d1d5db;
                color: #6b7280;
            }
            QPushButton#connectBtn {
                background-color: #1565c0;
                color: #ffffff;
                font-weight: 600;
                border: 1px solid #0d47a1;
                border-radius: 4px;
            }
            QPushButton#connectBtn:hover {
                background-color: #0d47a1;
            }
            QPushButton#connectBtn:disabled {
                background-color: #4b5563;
                border-color: #4b5563;
                color: #9ca3af;
            }
            QPushButton#disconnectBtn {
                background-color: #dc2626;
                color: #ffffff;
                font-weight: 600;
                border: 1px solid #b91c1c;
                border-radius: 4px;
            }
            QPushButton#disconnectBtn:hover {
                background-color: #b91c1c;
            }
            QPushButton#disconnectBtn:disabled {
                background-color: #4b5563;
                border-color: #4b5563;
                color: #9ca3af;
            }
            QFrame#moduleCard {
                background-color: #ffffff;
                border: 1px solid #d1d5db;
                border-radius: 8px;
            }
            QLabel#cardTitle {
                font-size: 22px;
                font-weight: bold;
                color: #111827;
                background-color: transparent;
            }
            QLabel#cardSubtitle {
                font-size: 14px;
                color: #4b5563;
                background-color: transparent;
            }
            QPushButton#moduleBtn {
                background-color: #1565c0;
                color: #ffffff;
                font-size: 16px;
                font-weight: 600;
                border: 1px solid #0d47a1;
                border-radius: 6px;
            }
            QPushButton#moduleBtn:hover {
                background-color: #0d47a1;
            }
        """)


if __name__ == "__main__":
    mp.freeze_support()
    app = QApplication(sys.argv)
    app.setStyle(FusionDropdownStyle("Fusion"))

    dlg = ModeSelectDialog()
    if dlg.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)

    window = HomeWindow(selected_channels=dlg.selected_channels)
    window.showMaximized()

    sys.exit(app.exec())
