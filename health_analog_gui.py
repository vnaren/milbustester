import sys
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QComboBox,
    QPushButton,
    QLabel,
    QLineEdit,
    QFrame,
    QMessageBox,
)
from PySide6.QtCore import Qt


class HealthCheckWindow(QWidget):
    def __init__(self, controller=None):
        super().__init__()
        self.controller = controller

        self.setWindowTitle("Health Check / Analog")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self._init_ui()
        self._apply_styles()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 12, 16, 12)
        main_layout.setSpacing(12)

        # Main GroupBox
        group_box = QGroupBox("Health Check / Analog")
        group_layout = QVBoxLayout(group_box)
        group_layout.setContentsMargins(16, 24, 16, 16)
        group_layout.setSpacing(14)

        # Top Control Row (Centered ComboBox + Button)
        top_row = QHBoxLayout()
        top_row.setSpacing(16)
        top_row.addStretch(1)

        self.combo_box = QComboBox()
        self.combo_box.addItems(["6", "8"])
        self.combo_box.setMinimumWidth(300)
        self.combo_box.setFixedHeight(40)
        top_row.addWidget(self.combo_box)

        self.health_btn = QPushButton("HEALTH/ANALOG")
        self.health_btn.setObjectName("healthBtn")
        self.health_btn.setFixedSize(240, 40)
        self.health_btn.clicked.connect(self.on_health_analog_clicked)
        top_row.addWidget(self.health_btn)

        top_row.addStretch(1)
        group_layout.addLayout(top_row)

        # Horizontal Separator Line
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        group_layout.addWidget(separator)

        # Hardcoded 4 Columns x 8 Rows Grid
        grid_layout = QGridLayout()
        grid_layout.setHorizontalSpacing(14)
        grid_layout.setVerticalSpacing(10)

        # --- Column 1 (Rows 0-7) ---
        self.label_01 = QLabel("Value of ADC read from the cont:")
        self.input_01 = QLineEdit()
        grid_layout.addWidget(self.label_01, 0, 0)
        grid_layout.addWidget(self.input_01, 0, 1)

        self.label_02 = QLabel("Value 02:")
        self.input_02 = QLineEdit()
        grid_layout.addWidget(self.label_02, 1, 0)
        grid_layout.addWidget(self.input_02, 1, 1)

        self.label_03 = QLabel("Value 03:")
        self.input_03 = QLineEdit()
        grid_layout.addWidget(self.label_03, 2, 0)
        grid_layout.addWidget(self.input_03, 2, 1)

        self.label_04 = QLabel("Value 04:")
        self.input_04 = QLineEdit()
        grid_layout.addWidget(self.label_04, 3, 0)
        grid_layout.addWidget(self.input_04, 3, 1)

        self.label_05 = QLabel("Value 05:")
        self.input_05 = QLineEdit()
        grid_layout.addWidget(self.label_05, 4, 0)
        grid_layout.addWidget(self.input_05, 4, 1)

        self.label_06 = QLabel("Value 06:")
        self.input_06 = QLineEdit()
        grid_layout.addWidget(self.label_06, 5, 0)
        grid_layout.addWidget(self.input_06, 5, 1)

        self.label_07 = QLabel("Value 07:")
        self.input_07 = QLineEdit()
        grid_layout.addWidget(self.label_07, 6, 0)
        grid_layout.addWidget(self.input_07, 6, 1)

        self.label_08 = QLabel("Value 08:")
        self.input_08 = QLineEdit()
        grid_layout.addWidget(self.label_08, 7, 0)
        grid_layout.addWidget(self.input_08, 7, 1)

        # --- Column 2 (Rows 0-7) ---
        self.label_09 = QLabel("Value 09:")
        self.input_09 = QLineEdit()
        grid_layout.addWidget(self.label_09, 0, 2)
        grid_layout.addWidget(self.input_09, 0, 3)

        self.label_10 = QLabel("Value 10:")
        self.input_10 = QLineEdit()
        grid_layout.addWidget(self.label_10, 1, 2)
        grid_layout.addWidget(self.input_10, 1, 3)

        self.label_11 = QLabel("Value 11:")
        self.input_11 = QLineEdit()
        grid_layout.addWidget(self.label_11, 2, 2)
        grid_layout.addWidget(self.input_11, 2, 3)

        self.label_12 = QLabel("Value 12:")
        self.input_12 = QLineEdit()
        grid_layout.addWidget(self.label_12, 3, 2)
        grid_layout.addWidget(self.input_12, 3, 3)

        self.label_13 = QLabel("Value 13:")
        self.input_13 = QLineEdit()
        grid_layout.addWidget(self.label_13, 4, 2)
        grid_layout.addWidget(self.input_13, 4, 3)

        self.label_14 = QLabel("Value 14:")
        self.input_14 = QLineEdit()
        grid_layout.addWidget(self.label_14, 5, 2)
        grid_layout.addWidget(self.input_14, 5, 3)

        self.label_15 = QLabel("Value 15:")
        self.input_15 = QLineEdit()
        grid_layout.addWidget(self.label_15, 6, 2)
        grid_layout.addWidget(self.input_15, 6, 3)

        self.label_16 = QLabel("Value 16:")
        self.input_16 = QLineEdit()
        grid_layout.addWidget(self.label_16, 7, 2)
        grid_layout.addWidget(self.input_16, 7, 3)

        # --- Column 3 (Rows 0-7) ---
        self.label_17 = QLabel("Value 17:")
        self.input_17 = QLineEdit()
        grid_layout.addWidget(self.label_17, 0, 4)
        grid_layout.addWidget(self.input_17, 0, 5)

        self.label_18 = QLabel("Value 18:")
        self.input_18 = QLineEdit()
        grid_layout.addWidget(self.label_18, 1, 4)
        grid_layout.addWidget(self.input_18, 1, 5)

        self.label_19 = QLabel("Value 19:")
        self.input_19 = QLineEdit()
        grid_layout.addWidget(self.label_19, 2, 4)
        grid_layout.addWidget(self.input_19, 2, 5)

        self.label_20 = QLabel("Value 20:")
        self.input_20 = QLineEdit()
        grid_layout.addWidget(self.label_20, 3, 4)
        grid_layout.addWidget(self.input_20, 3, 5)

        self.label_21 = QLabel("Value 21:")
        self.input_21 = QLineEdit()
        grid_layout.addWidget(self.label_21, 4, 4)
        grid_layout.addWidget(self.input_21, 4, 5)

        self.label_22 = QLabel("Value 22:")
        self.input_22 = QLineEdit()
        grid_layout.addWidget(self.label_22, 5, 4)
        grid_layout.addWidget(self.input_22, 5, 5)

        self.label_23 = QLabel("Value 23:")
        self.input_23 = QLineEdit()
        grid_layout.addWidget(self.label_23, 6, 4)
        grid_layout.addWidget(self.input_23, 6, 5)

        self.label_24 = QLabel("Value 24:")
        self.input_24 = QLineEdit()
        grid_layout.addWidget(self.label_24, 7, 4)
        grid_layout.addWidget(self.input_24, 7, 5)

        # --- Column 4 (Rows 0-7) ---
        self.label_25 = QLabel("Value 25:")
        self.input_25 = QLineEdit()
        grid_layout.addWidget(self.label_25, 0, 6)
        grid_layout.addWidget(self.input_25, 0, 7)

        self.label_26 = QLabel("Value 26:")
        self.input_26 = QLineEdit()
        grid_layout.addWidget(self.label_26, 1, 6)
        grid_layout.addWidget(self.input_26, 1, 7)

        self.label_27 = QLabel("Value 27:")
        self.input_27 = QLineEdit()
        grid_layout.addWidget(self.label_27, 2, 6)
        grid_layout.addWidget(self.input_27, 2, 7)

        self.label_28 = QLabel("Value 28:")
        self.input_28 = QLineEdit()
        grid_layout.addWidget(self.label_28, 3, 6)
        grid_layout.addWidget(self.input_28, 3, 7)

        self.label_29 = QLabel("Value 29:")
        self.input_29 = QLineEdit()
        grid_layout.addWidget(self.label_29, 4, 6)
        grid_layout.addWidget(self.input_29, 4, 7)

        self.label_30 = QLabel("Value 30:")
        self.input_30 = QLineEdit()
        grid_layout.addWidget(self.label_30, 5, 6)
        grid_layout.addWidget(self.input_30, 5, 7)

        self.label_31 = QLabel("Value 31:")
        self.input_31 = QLineEdit()
        grid_layout.addWidget(self.label_31, 6, 6)
        grid_layout.addWidget(self.input_31, 6, 7)

        self.label_32 = QLabel("Value 32:")
        self.input_32 = QLineEdit()
        grid_layout.addWidget(self.label_32, 7, 6)
        grid_layout.addWidget(self.input_32, 7, 7)

        for row in range(8):
            grid_layout.setRowStretch(row, 1)

        group_layout.addLayout(grid_layout, stretch=1)
        main_layout.addWidget(group_box, stretch=1)

        # Bottom Close Button
        bottom_row = QHBoxLayout()
        bottom_row.addStretch()

        self.close_btn = QPushButton("Close")
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.setFixedSize(150, 40)
        self.close_btn.clicked.connect(self.close)
        bottom_row.addWidget(self.close_btn)

        bottom_row.addStretch()
        main_layout.addLayout(bottom_row)

    def on_health_analog_clicked(self):
        if self.controller is None:
            QMessageBox.warning(self, "Not Connected", "No 1553 controller attached.")
            return

        try:
            # Optional: If your hardware requires a BC-to-RT trigger command first, uncomment below:
            # selected_mode = int(self.combo_box.currentText())
            # self.controller.send_bc_to_rt(self.controller.rt_addr, self.controller.sub_addr, [selected_mode])

            # RT-to-BC: Read 32 words using the RT & Sub-Address configured on the Home Page
            status_word, data = self.controller.receive_rt_to_bc(
                self.controller.rt_addr,
                self.controller.sub_addr,
                32,
            )

            self.input_01.setText(f"{data[0]:04X}")
            self.input_02.setText(f"{data[1]:04X}")
            self.input_03.setText(f"{data[2]:04X}")
            self.input_04.setText(f"{data[3]:04X}")
            self.input_05.setText(f"{data[4]:04X}")
            self.input_06.setText(f"{data[5]:04X}")
            self.input_07.setText(f"{data[6]:04X}")
            self.input_08.setText(f"{data[7]:04X}")
            self.input_09.setText(f"{data[8]:04X}")
            self.input_10.setText(f"{data[9]:04X}")
            self.input_11.setText(f"{data[10]:04X}")
            self.input_12.setText(f"{data[11]:04X}")
            self.input_13.setText(f"{data[12]:04X}")
            self.input_14.setText(f"{data[13]:04X}")
            self.input_15.setText(f"{data[14]:04X}")
            self.input_16.setText(f"{data[15]:04X}")
            self.input_17.setText(f"{data[16]:04X}")
            self.input_18.setText(f"{data[17]:04X}")
            self.input_19.setText(f"{data[18]:04X}")
            self.input_20.setText(f"{data[19]:04X}")
            self.input_21.setText(f"{data[20]:04X}")
            self.input_22.setText(f"{data[21]:04X}")
            self.input_23.setText(f"{data[22]:04X}")
            self.input_24.setText(f"{data[23]:04X}")
            self.input_25.setText(f"{data[24]:04X}")
            self.input_26.setText(f"{data[25]:04X}")
            self.input_27.setText(f"{data[26]:04X}")
            self.input_28.setText(f"{data[27]:04X}")
            self.input_29.setText(f"{data[28]:04X}")
            self.input_30.setText(f"{data[29]:04X}")
            self.input_31.setText(f"{data[30]:04X}")
            self.input_32.setText(f"{data[31]:04X}")

        except Exception as e:
            QMessageBox.critical(self, "1553 Communication Error", str(e))

    def _apply_styles(self):
        # Leave QComboBox borders unstyled so Fusion draws crisp native dropdown arrows
        self.setStyleSheet("""
            QWidget {
                background-color: #f3f4f6;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 16px;
                color: #111827;
            }
            QLabel {
                background-color: transparent;
            }
            QGroupBox {
                border: 1px solid #d1d5db;
                border-radius: 6px;
                margin-top: 16px;
                background-color: #f9fafb;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 12px;
                font-size: 22px;
                font-weight: bold;
                color: #111827;
            }
            QComboBox {
                background-color: #ffffff;
                color: #111827;
                font-size: 16px;
            }
            QComboBox QAbstractItemView {
                background-color: #ffffff;
                color: #111827;
                selection-background-color: #1565c0;
                selection-color: #ffffff;
            }
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #6b7280;
                border-radius: 4px;
                padding: 4px 8px;
                min-height: 30px;
                max-height: 30px;
                font-size: 16px;
            }
            QLineEdit:focus {
                border: 1px solid #1565c0;
            }
            QPushButton#healthBtn {
                background-color: #1565c0;
                color: #ffffff;
                font-size: 16px;
                font-weight: 600;
                border: 1px solid #0d47a1;
                border-radius: 4px;
            }
            QPushButton#healthBtn:hover {
                background-color: #0d47a1;
            }
            QPushButton#closeBtn {
                background-color: #e5e7eb;
                color: #111827;
                border: 1px solid #9ca3af;
                border-radius: 4px;
                font-size: 16px;
            }
            QPushButton#closeBtn:hover {
                background-color: #d1d5db;
            }
        """)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = HealthCheckWindow()
    window.showMaximized()
    sys.exit(app.exec())
