import math
import multiprocessing as mp
import os
import queue
import sys

from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QPushButton,
    QLabel,
    QDoubleSpinBox,
    QSpinBox,
    QCheckBox,
    QMessageBox,
)
from PySide6.QtCore import Qt, QTimer
import pyqtgraph as pg

from sine_wave_worker import persistent_worker_loop, TX_SUB_ADDR, RX_SUB_ADDR


# 5 curves plotted per channel graph: (name, hex_color, line_width, Qt.PenStyle)
CURVE_SPECS = [
    ("Command",      "#1565c0", 5, Qt.PenStyle.SolidLine),    # Sent command
    ("Pos Cmd (FB)", "#dc2626", 2, Qt.PenStyle.DashLine),     # Word 0 / 8
    ("Pos Feedback", "#16a34a", 2, Qt.PenStyle.DotLine),      # Word 1 / 9
    ("MI Sensor",    "#d97706", 2, Qt.PenStyle.DashDotLine),  # Word 2 / 10
    ("Line Current", "#9333ea", 2, Qt.PenStyle.SolidLine),    # Word 6 / 14
]
NUM_CURVES = len(CURVE_SPECS)

CHANNEL_DEFAULTS = [
    (5.0, 1.0, 0.0, 0.0, 20.0),    # Ch1
    (3.0, 2.0, 1.0, 90.0, 15.0),   # Ch2
    (4.0, 1.5, 0.0, 180.0, 20.0),  # Ch3
    (2.5, 3.0, -1.0, 45.0, 10.0),  # Ch4
]


def _channel_plot_title(ch_idx: int, total_channels: int) -> str:
    if total_channels == 4 and ch_idx >= 2:
        src_num = (ch_idx % 2) + 1
        return f"Channel {ch_idx + 1} (Ch{src_num} Mirror) — Command & Feedback"
    return f"Channel {ch_idx + 1} — Command & Feedback"


def _create_channel_curves(pw: pg.PlotWidget) -> list:
    """Create the 5 standard curves on a PlotWidget using CURVE_SPECS."""
    curves = []
    for name, color, width, style in CURVE_SPECS:
        curve = pw.plot(
            [], [], name=name, pen=pg.mkPen(color=color, width=width, style=style)
        )
        curves.append(curve)
    return curves


class EnlargedPlotDialog(QDialog):
    """Pop-out maximized viewer for a single channel or all channels."""

    def __init__(self, channel_indices: list[int], total_channels: int, parent=None):
        super().__init__(parent)
        self.channel_indices = channel_indices
        self.total_channels = total_channels
        self.plot_widgets: dict[int, pg.PlotWidget] = {}
        self.curves: dict[int, list] = {}

        if len(channel_indices) == 1:
            ch_num = channel_indices[0] + 1
            self.setWindowTitle(f"Channel {ch_num} — Live Plot Viewer (Enlarged)")
        else:
            self.setWindowTitle("All Channels — Live Plot Viewer (Enlarged Multi-View)")

        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Top toolbar
        top_bar = QHBoxLayout()
        info_text = (
            f"Channel {channel_indices[0] + 1} Enlarged Live View"
            if len(channel_indices) == 1
            else f"{len(channel_indices)}-Channel Enlarged Multi-View"
        )
        info_lbl = QLabel(info_text)
        info_lbl.setStyleSheet("font-size: 15px; font-weight: 600; color: #111827;")
        top_bar.addWidget(info_lbl)
        top_bar.addStretch()

        fit_btn = QPushButton("Fit All")
        fit_btn.setFixedHeight(34)
        fit_btn.clicked.connect(self._fit_all)
        top_bar.addWidget(fit_btn)

        dock_btn = QPushButton("Restore / Dock Back to Dashboard")
        dock_btn.setFixedHeight(34)
        dock_btn.clicked.connect(self.close)
        top_bar.addWidget(dock_btn)

        layout.addLayout(top_bar)

        # Plots grid
        grid = QGridLayout()
        grid.setSpacing(12)

        for pos, ch_idx in enumerate(channel_indices):
            pw = pg.PlotWidget()
            pw.setBackground("#ffffff")
            pw.showGrid(x=True, y=True, alpha=0.3)
            pw.setTitle(
                _channel_plot_title(ch_idx, self.total_channels),
                color="#111827",
                size="12pt",
            )
            pw.setLabel("left", "Voltage", units="V")
            pw.setLabel("bottom", "Time", units="s")
            pw.setYRange(-10.5, 10.5)
            pw.addLegend(offset=(10, 10), colCount=2, verSpacing=-2)

            self.plot_widgets[ch_idx] = pw
            self.curves[ch_idx] = _create_channel_curves(pw)

            if len(channel_indices) == 4:
                grid.addWidget(pw, pos // 2, pos % 2)
            else:
                grid.addWidget(pw, pos, 0)

        layout.addLayout(grid, stretch=1)

    def update_data(
        self,
        time_data: list,
        series_data: list[list[list[float]]],
        rolling: bool,
        window_sec: float,
    ):
        for ch_idx in self.channel_indices:
            for c_idx, curve in enumerate(self.curves[ch_idx]):
                curve.setData(time_data, series_data[ch_idx][c_idx])

            if time_data and rolling:
                latest_t = time_data[-1]
                pw = self.plot_widgets[ch_idx]
                if latest_t <= window_sec:
                    pw.setXRange(0, window_sec, padding=0)
                else:
                    pw.setXRange(latest_t - window_sec, latest_t, padding=0)

    def _fit_all(self):
        parent = self.parent()
        if parent is not None and parent.time_data:
            max_t = max(parent.time_data[-1], 0.1)
            for pw in self.plot_widgets.values():
                pw.setXRange(0, max_t)
                pw.setYRange(-10.5, 10.5)


class SineWaveWindow(QWidget):
    def __init__(self, controller=None, channels: int = 1):
        super().__init__()
        self.controller = controller
        self.num_channels = channels if channels in (1, 2, 4) else 1
        self.worker_proc: mp.Process | None = None
        self.cmd_queue: mp.Queue | None = None
        self.data_queue: mp.Queue | None = None
        self.stop_event = None
        self._saved_conn_info = None
        self._is_streaming = False
        self.current_duration = 20.0
        self.enlarged_dialogs: list[EnlargedPlotDialog] = []

        mode_names = {1: "Single Channel", 2: "Dual Channel", 4: "4-Channel"}
        self.mode_name = mode_names[self.num_channels]
        self.setWindowTitle(f"Sine Wave Generator & Live Plot [{self.mode_name}]")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )

        # Poll the persistent child process queue (~30 FPS) on the UI thread
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._poll_queue)

        # Data buffers: series_data[channel_idx][curve_idx] -> list[float]
        self.time_data: list[float] = []
        self.series_data: list[list[list[float]]] = [
            [[] for _ in range(NUM_CURVES)] for _ in range(self.num_channels)
        ]

        # UI control lists (indexed 0 .. num_channels - 1)
        self.ch_controls: list[dict] = []
        self.plot_widgets: list[pg.PlotWidget] = []
        self.curves: list[list] = []

        self._init_ui()
        self._apply_styles()
        self._ensure_worker_started()

    def _ensure_worker_started(self):
        """Pre-spawn one background worker process so Start Streaming has zero spawn delay."""
        if self.worker_proc is not None and self.worker_proc.is_alive():
            return

        self.cmd_queue = mp.Queue()
        self.data_queue = mp.Queue()
        self.stop_event = mp.Event()
        self.worker_proc = mp.Process(
            target=persistent_worker_loop,
            args=(self.cmd_queue, self.data_queue, self.stop_event),
            daemon=True,
        )
        self.worker_proc.start()

    def _build_channel_group(self, ch_idx: int) -> QGroupBox:
        """Build a parameter QGroupBox for a single channel."""
        amp_def, freq_def, off_def, phase_def, dur_def = CHANNEL_DEFAULTS[ch_idx]
        title = (
            "Sine Wave Parameters (-10V to +10V)"
            if self.num_channels == 1
            else f"Channel {ch_idx + 1} Parameters (-10V to +10V)"
        )
        group = QGroupBox(title)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(12, 18, 12, 10)
        layout.setSpacing(8)

        enable_cb = QCheckBox(f"Enable Channel {ch_idx + 1}")
        enable_cb.setChecked(True)
        if self.num_channels > 1:
            layout.addWidget(enable_cb)
        else:
            enable_cb.hide()

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)

        amp_spin = QDoubleSpinBox()
        amp_spin.setRange(0.0, 10.0)
        amp_spin.setSingleStep(0.5)
        amp_spin.setValue(1.0 if self.num_channels == 1 else amp_def)
        amp_spin.setSuffix(" V")
        amp_spin.setMinimumHeight(30)

        freq_spin = QDoubleSpinBox()
        freq_spin.setRange(0.05, 20.0)
        freq_spin.setSingleStep(0.1)
        freq_spin.setValue(1.0 if self.num_channels == 1 else freq_def)
        freq_spin.setSuffix(" Hz")
        freq_spin.setMinimumHeight(30)

        offset_spin = QDoubleSpinBox()
        offset_spin.setRange(-10.0, 10.0)
        offset_spin.setSingleStep(0.5)
        offset_spin.setValue(0.0 if self.num_channels == 1 else off_def)
        offset_spin.setSuffix(" V")
        offset_spin.setMinimumHeight(30)

        phase_spin = QDoubleSpinBox()
        phase_spin.setRange(0.0, 360.0)
        phase_spin.setSingleStep(15.0)
        phase_spin.setValue(0.0 if self.num_channels == 1 else phase_def)
        phase_spin.setSuffix(" °")
        phase_spin.setMinimumHeight(30)

        dur_spin = QDoubleSpinBox()
        dur_spin.setRange(0.5, 300.0)
        dur_spin.setSingleStep(1.0)
        dur_spin.setValue(5.0 if self.num_channels == 1 else dur_def)
        dur_spin.setSuffix(" s")
        dur_spin.setMinimumHeight(30)

        grid.addWidget(QLabel("Amplitude:"), 0, 0)
        grid.addWidget(amp_spin, 0, 1)
        grid.addWidget(QLabel("Frequency:"), 0, 2)
        grid.addWidget(freq_spin, 0, 3)
        grid.addWidget(QLabel("DC Offset:"), 0, 4)
        grid.addWidget(offset_spin, 0, 5)

        grid.addWidget(QLabel("Phase Shift:"), 1, 0)
        grid.addWidget(phase_spin, 1, 1)
        grid.addWidget(QLabel("Duration:"), 1, 2)
        grid.addWidget(dur_spin, 1, 3)

        layout.addLayout(grid)

        ctrl = {
            "enable": enable_cb,
            "amp": amp_spin,
            "freq": freq_spin,
            "offset": offset_spin,
            "phase": phase_spin,
            "duration": dur_spin,
        }
        enable_cb.toggled.connect(
            lambda checked, c=ctrl: self._toggle_channel_inputs(c, checked)
        )
        self.ch_controls.append(ctrl)
        return group

    def _toggle_channel_inputs(self, ctrl: dict, enabled: bool):
        for key in ("amp", "freq", "offset", "phase", "duration"):
            ctrl[key].setEnabled(enabled and not self._is_streaming)

    def _build_plot_panel(self, ch_idx: int) -> QWidget:
        """Build a titled plot container with an Enlarge button."""
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(4)

        if self.num_channels > 1:
            hdr = QHBoxLayout()
            hdr.setContentsMargins(4, 0, 4, 0)
            hdr.addStretch()
            lbl = QLabel(_channel_plot_title(ch_idx, self.num_channels))
            lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #111827;")
            hdr.addWidget(lbl)
            hdr.addStretch()

            enlarge_btn = QPushButton("Enlarge")
            enlarge_btn.setObjectName("closeBtn")
            enlarge_btn.setFixedSize(78, 26)
            enlarge_btn.clicked.connect(
                lambda _=False, idx=ch_idx: self._open_enlarged([idx])
            )
            hdr.addWidget(enlarge_btn)
            vbox.addLayout(hdr)

        pw = pg.PlotWidget()
        pw.setBackground("#ffffff")
        pw.showGrid(x=True, y=True, alpha=0.3)
        pw.setLabel("left", "Voltage", units="V")
        pw.setLabel("bottom", "Time", units="s")
        pw.setYRange(-10.5, 10.5)
        pw.addLegend(offset=(10, 10), colCount=2, verSpacing=-2)

        self.plot_widgets.append(pw)
        self.curves.append(_create_channel_curves(pw))
        vbox.addWidget(pw, stretch=1)
        return container

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(14, 12, 14, 12)
        main_layout.setSpacing(10)

        # --- Top Parameter Group Boxes ---
        params_grid = QGridLayout()
        params_grid.setSpacing(10)

        for i in range(self.num_channels):
            gb = self._build_channel_group(i)
            if self.num_channels == 1:
                params_grid.addWidget(gb, 0, 0)
            else:
                params_grid.addWidget(gb, i // 2, i % 2)

        main_layout.addLayout(params_grid)

        # --- Shared Control Bar (Time Step, Rolling Window, Action Buttons) ---
        toolbar = QHBoxLayout()
        toolbar.setSpacing(12)

        toolbar.addWidget(QLabel("Time Step (Δt):"))
        self.dt_input = QSpinBox()
        self.dt_input.setRange(1, 100)
        self.dt_input.setValue(10 if self.num_channels == 1 else 20)
        self.dt_input.setSuffix(" ms")
        self.dt_input.setMinimumHeight(34)
        self.dt_input.setFixedWidth(95)
        toolbar.addWidget(self.dt_input)

        toolbar.addSpacing(8)

        self.rolling_checkbox = QCheckBox("Rolling Window:")
        self.rolling_checkbox.setChecked(True)
        self.rolling_checkbox.toggled.connect(self._on_rolling_toggled)
        toolbar.addWidget(self.rolling_checkbox)

        self.window_input = QDoubleSpinBox()
        self.window_input.setRange(0.5, 60.0)
        self.window_input.setSingleStep(1.0)
        self.window_input.setValue(5.0)
        self.window_input.setSuffix(" s")
        self.window_input.setMinimumHeight(34)
        self.window_input.setFixedWidth(95)
        toolbar.addWidget(self.window_input)

        toolbar.addStretch()

        self.start_btn = QPushButton("Start Streaming")
        self.start_btn.setObjectName("startBtn")
        self.start_btn.setFixedSize(160, 38)
        self.start_btn.clicked.connect(self.start_streaming)
        toolbar.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("stopBtn")
        self.stop_btn.setFixedSize(100, 38)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_streaming)
        toolbar.addWidget(self.stop_btn)

        self.clear_btn = QPushButton("Clear Plot")
        self.clear_btn.setObjectName("closeBtn")
        self.clear_btn.setFixedSize(110, 38)
        self.clear_btn.clicked.connect(self.clear_plot)
        toolbar.addWidget(self.clear_btn)

        self.fit_btn = QPushButton("Fit All")
        self.fit_btn.setObjectName("closeBtn")
        self.fit_btn.setFixedSize(95, 38)
        self.fit_btn.clicked.connect(self.fit_all_plot)
        toolbar.addWidget(self.fit_btn)

        if self.num_channels == 2:
            self.enlarge_all_btn = QPushButton("Enlarge All")
            self.enlarge_all_btn.setObjectName("closeBtn")
            self.enlarge_all_btn.setFixedSize(110, 38)
            self.enlarge_all_btn.clicked.connect(lambda: self._open_enlarged([0, 1]))
            toolbar.addWidget(self.enlarge_all_btn)

        if self.num_channels == 4:
            self.enlarge_all_btn = QPushButton("Enlarge All")
            self.enlarge_all_btn.setObjectName("closeBtn")
            self.enlarge_all_btn.setFixedSize(110, 38)
            self.enlarge_all_btn.clicked.connect(
                lambda: self._open_enlarged([0, 1, 2, 3])
            )
            toolbar.addWidget(self.enlarge_all_btn)

        main_layout.addLayout(toolbar)

        # --- Live Plot Area ---
        pg.setConfigOptions(antialias=True)
        plots_grid = QGridLayout()
        plots_grid.setSpacing(10)

        for i in range(self.num_channels):
            panel = self._build_plot_panel(i)
            if self.num_channels == 4:
                plots_grid.addWidget(panel, i // 2, i % 2)
            else:
                plots_grid.addWidget(panel, i, 0)

        main_layout.addLayout(plots_grid, stretch=1)

        # --- Bottom Status Bar & Close Button ---
        bottom_row = QHBoxLayout()
        self.status_label = QLabel(
            f"Ready. Logs will be saved to the 'logs/' folder. Mode: {self.mode_name}."
        )
        self.status_label.setObjectName("statusLabel")
        bottom_row.addWidget(self.status_label, stretch=1)

        self.close_btn = QPushButton("Close")
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.setFixedSize(140, 38)
        self.close_btn.clicked.connect(self.close)
        bottom_row.addWidget(self.close_btn)

        bottom_row.addStretch(1)
        main_layout.addLayout(bottom_row)

    def _open_enlarged(self, channel_indices: list[int]):
        dlg = EnlargedPlotDialog(channel_indices, self.num_channels, parent=self)
        dlg.update_data(
            self.time_data,
            self.series_data,
            self.rolling_checkbox.isChecked(),
            self.window_input.value(),
        )
        dlg.finished.connect(lambda _=0, d=dlg: self._remove_enlarged(d))
        self.enlarged_dialogs.append(dlg)
        dlg.showMaximized()

    def _remove_enlarged(self, dlg: EnlargedPlotDialog):
        if dlg in self.enlarged_dialogs:
            self.enlarged_dialogs.remove(dlg)

    def _on_rolling_toggled(self, checked: bool):
        self.window_input.setEnabled(checked)
        if not checked and self._is_streaming:
            for pw in self.plot_widgets:
                pw.setXRange(0, self.current_duration)

    def start_streaming(self):
        self._ensure_worker_started()

        while True:
            try:
                self.data_queue.get_nowait()
            except queue.Empty:
                break

        ch_configs = []
        clamping_warn = False
        enabled_durations = []

        for ctrl in self.ch_controls:
            enabled = ctrl["enable"].isChecked()
            amp = ctrl["amp"].value()
            freq = ctrl["freq"].value()
            offset = ctrl["offset"].value()
            phase_rad = math.radians(ctrl["phase"].value())
            dur = ctrl["duration"].value()

            if enabled:
                enabled_durations.append(dur)
                if (offset + amp > 10.0) or (offset - amp < -10.0):
                    clamping_warn = True

            ch_configs.append(
                {
                    "enabled": enabled,
                    "amp": amp,
                    "freq": freq,
                    "offset": offset,
                    "phase_rad": phase_rad,
                    "duration_sec": dur,
                }
            )

        if not enabled_durations:
            QMessageBox.warning(
                self, "No Active Channel", "Enable at least one channel before streaming."
            )
            return

        if clamping_warn:
            QMessageBox.warning(
                self,
                "Voltage Clamping",
                "Amplitude + Offset exceeds ±10V on one or more channels. Values will be clamped to [-10V, +10V].",
            )

        dt_sec = self.dt_input.value() / 1000.0
        self.current_duration = max(enabled_durations)

        self.clear_plot()
        for pw in self.plot_widgets:
            pw.setYRange(-10.5, 10.5)
            if self.rolling_checkbox.isChecked():
                pw.setXRange(0, self.window_input.value(), padding=0)
            else:
                pw.setXRange(0, self.current_duration)

        use_hardware = (
            self.controller is not None
            and getattr(self.controller, "is_connected", False)
        )
        cardnum = 0
        rt_addr = 8
        self._saved_conn_info = None

        if use_hardware:
            cardnum = self.controller.cardnum
            rt_addr = self.controller.rt_addr
            self._saved_conn_info = (
                self.controller.cardnum,
                self.controller.rt_addr,
                self.controller.sub_addr,
            )
            self.controller.disconnect()

        config = {
            "use_hardware": use_hardware,
            "cardnum": cardnum,
            "rt_addr": rt_addr,
            "tx_sub_addr": TX_SUB_ADDR,
            "rx_sub_addr": RX_SUB_ADDR,
            "num_channels": self.num_channels,
            "channels": ch_configs,
            "dt_sec": dt_sec,
            "log_dir": "logs",
        }

        self._is_streaming = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.clear_btn.setEnabled(False)
        self._set_inputs_enabled(False)

        mode_text = (
            f"Hardware 1553 ({self.mode_name})"
            if use_hardware
            else f"Simulated ({self.mode_name})"
        )
        self.status_label.setText(f"Streaming in progress — {mode_text}...")

        self.cmd_queue.put(("START", config))
        self.poll_timer.start(33)

    def stop_streaming(self):
        if self._is_streaming and self.stop_event is not None:
            self.stop_btn.setEnabled(False)
            self.status_label.setText("Stopping stream and saving logs...")
            self.stop_event.set()

    def _poll_queue(self):
        if self.data_queue is None:
            return

        new_points = False
        done_received = False
        log_paths = ("", "")
        error_msg = None

        while True:
            try:
                msg_type, payload = self.data_queue.get_nowait()
            except queue.Empty:
                break

            if msg_type == "DATA":
                for t_val, cmd_vs, fb_vs in payload:
                    self.time_data.append(t_val)
                    for i in range(self.num_channels):
                        self.series_data[i][0].append(cmd_vs[i])
                        fb_group = fb_vs[i]  # [pos_cmd, pos_fb, mi_sensor, line_current]
                        self.series_data[i][1].append(fb_group[0])
                        self.series_data[i][2].append(fb_group[1])
                        self.series_data[i][3].append(fb_group[2])
                        self.series_data[i][4].append(fb_group[3])
                new_points = True
            elif msg_type == "ERROR":
                error_msg = payload
            elif msg_type == "DONE":
                log_paths = payload
                done_received = True

        if new_points:
            self._update_plot()

        if error_msg is not None:
            QMessageBox.critical(self, "Streaming / 1553 Error", error_msg)

        if done_received or (
            self.worker_proc is not None and not self.worker_proc.is_alive()
        ):
            self._finish_streaming(log_paths)

    def _finish_streaming(self, log_paths: tuple[str, str]):
        self.poll_timer.stop()
        self._is_streaming = False

        if self._saved_conn_info is not None and self.controller is not None:
            cardnum, rt_addr, sub_addr = self._saved_conn_info
            self._saved_conn_info = None
            try:
                self.controller.connect(cardnum, rt_addr, sub_addr)
            except Exception as e:
                QMessageBox.warning(
                    self,
                    "Reconnect Warning",
                    f"Stream finished, but failed to reconnect main controller: {e}",
                )

        self._update_plot()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.clear_btn.setEnabled(True)
        self._set_inputs_enabled(True)

        cmd_path, fb_path = log_paths if isinstance(log_paths, tuple) else (log_paths, "")
        if cmd_path and fb_path:
            self.status_label.setText(
                f"Done ({len(self.time_data)} points). Saved: "
                f"{os.path.basename(cmd_path)} & {os.path.basename(fb_path)}"
            )
        else:
            self.status_label.setText("Stopped. No data logged.")

    def clear_plot(self):
        self.time_data.clear()
        win = self.window_input.value()
        for i in range(self.num_channels):
            for c_idx in range(NUM_CURVES):
                self.series_data[i][c_idx].clear()
                self.curves[i][c_idx].setData([], [])
            self.plot_widgets[i].setYRange(-10.5, 10.5)
            self.plot_widgets[i].setXRange(0, win, padding=0)
        for dlg in self.enlarged_dialogs:
            dlg.update_data(self.time_data, self.series_data, False, win)
        self.status_label.setText(f"Plot cleared. Mode: {self.mode_name}.")

    def fit_all_plot(self):
        if not self.time_data:
            return
        max_t = max(self.time_data[-1], 0.1)
        for pw in self.plot_widgets:
            pw.setXRange(0, max_t)
            pw.setYRange(-10.5, 10.5)

    def _set_inputs_enabled(self, enabled: bool):
        self.dt_input.setEnabled(enabled)
        for ctrl in self.ch_controls:
            ctrl["enable"].setEnabled(enabled)
            ch_active = enabled and ctrl["enable"].isChecked()
            for key in ("amp", "freq", "offset", "phase", "duration"):
                ctrl[key].setEnabled(ch_active)

    def _update_plot(self):
        rolling = self.rolling_checkbox.isChecked()
        win = self.window_input.value()

        for i in range(self.num_channels):
            for c_idx, curve in enumerate(self.curves[i]):
                curve.setData(self.time_data, self.series_data[i][c_idx])

            if self.time_data and rolling:
                latest_t = self.time_data[-1]
                pw = self.plot_widgets[i]
                if latest_t <= win:
                    pw.setXRange(0, win, padding=0)
                else:
                    pw.setXRange(latest_t - win, latest_t, padding=0)

        for dlg in self.enlarged_dialogs:
            dlg.update_data(self.time_data, self.series_data, rolling, win)

    def shutdown_worker(self):
        self.poll_timer.stop()
        self._is_streaming = False

        for dlg in list(self.enlarged_dialogs):
            dlg.close()

        if self.worker_proc is not None and self.worker_proc.is_alive():
            if self.stop_event is not None:
                self.stop_event.set()
            if self.cmd_queue is not None:
                try:
                    self.cmd_queue.put_nowait(("EXIT", None))
                except Exception:
                    pass
            if self.data_queue is not None:
                attempts = 0
                while self.worker_proc.is_alive() and attempts < 20:
                    try:
                        self.data_queue.get(timeout=0.05)
                    except queue.Empty:
                        attempts += 1
            self.worker_proc.join(timeout=1.5)
            if self.worker_proc.is_alive():
                self.worker_proc.terminate()
                self.worker_proc.join(timeout=1.0)
            self.worker_proc.close()
            self.worker_proc = None

        for q in (self.cmd_queue, self.data_queue):
            if q is not None:
                q.close()
        self.cmd_queue = None
        self.data_queue = None
        self.stop_event = None

        if self._saved_conn_info is not None and self.controller is not None:
            cardnum, rt_addr, sub_addr = self._saved_conn_info
            self._saved_conn_info = None
            try:
                self.controller.connect(cardnum, rt_addr, sub_addr)
            except Exception:
                pass

    def showEvent(self, event):
        super().showEvent(event)
        # Clear any stale plot and warm up worker when reopened from home screen
        # (spontaneous events like un-minimizing keep the current plot intact)
        if not event.spontaneous() and not self._is_streaming:
            self.clear_plot()
            self.status_label.setText(
                f"Ready. Logs will be saved to the 'logs/' folder. Mode: {self.mode_name}."
            )
            self._ensure_worker_started()

    def closeEvent(self, event):
        self.shutdown_worker()
        self.clear_plot()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.clear_btn.setEnabled(True)
        self._set_inputs_enabled(True)
        self.status_label.setText(
            f"Ready. Logs will be saved to the 'logs/' folder. Mode: {self.mode_name}."
        )
        event.accept()

    def _apply_styles(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #f3f4f6;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 14px;
                color: #111827;
            }
            QLabel, QCheckBox {
                background-color: transparent;
            }
            QLabel#statusLabel {
                font-size: 13px;
                color: #374151;
            }
            QGroupBox {
                border: 1px solid #d1d5db;
                border-radius: 6px;
                margin-top: 12px;
                background-color: #f9fafb;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 8px;
                left: 10px;
                font-size: 15px;
                font-weight: 700;
                color: #111827;
            }
            QDoubleSpinBox, QSpinBox {
                background-color: #ffffff;
                color: #111827;
                font-size: 14px;
            }
            QPushButton#startBtn {
                background-color: #1565c0;
                color: #ffffff;
                font-weight: 600;
                border: 1px solid #0d47a1;
                border-radius: 4px;
            }
            QPushButton#startBtn:hover {
                background-color: #0d47a1;
            }
            QPushButton#startBtn:disabled {
                background-color: #93c5fd;
                border-color: #93c5fd;
            }
            QPushButton#stopBtn {
                background-color: #dc2626;
                color: #ffffff;
                font-weight: 600;
                border: 1px solid #b91c1c;
                border-radius: 4px;
            }
            QPushButton#stopBtn:hover {
                background-color: #b91c1c;
            }
            QPushButton#stopBtn:disabled {
                background-color: #fca5a5;
                border-color: #fca5a5;
            }
            QPushButton#closeBtn {
                background-color: #e5e7eb;
                color: #111827;
                border: 1px solid #9ca3af;
                border-radius: 4px;
            }
            QPushButton#closeBtn:hover {
                background-color: #d1d5db;
            }
        """)


if __name__ == "__main__":
    mp.freeze_support()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    # Pass 1, 2, or 4 on the command line to test each layout standalone
    ch = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    window = SineWaveWindow(channels=ch)
    window.showMaximized()
    sys.exit(app.exec())