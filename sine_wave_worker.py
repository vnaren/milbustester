import datetime
import math
import os
import time

# Verified ICD sub-addresses (BC->RT on SA 4, RT->BC on SA 5)
TX_SUB_ADDR = 4
RX_SUB_ADDR = 5

FEEDBACK_WORD_COUNT = 15

# Column headers for command logs (modify names later as needed)
COMMAND_HEADERS = {
    1: ["timestamp", "value1"],
    2: ["timestamp", "value1", "value2"],
    4: ["timestamp", "value1", "value2", "value3", "value4"],
}

# Column headers for 15-word feedback log (modify names later as needed)
FEEDBACK_HEADERS = [
    "timestamp",
    "value1",
    "value2",
    "value3",
    "value4",
    "value5",
    "value6",
    "value7",
    "value8",
    "value9",
    "value10",
    "value11",
    "value12",
    "value13",
    "value14",
    "value15",
]


def tohex(voltage: float) -> int:
    """Convert voltage [-10V, +10V] to 16-bit command word (BC -> RT)."""
    v = max(-10.0, min(10.0, float(voltage)))
    if v > 0:
        decimal_value = (v / 10.0) * 8191
    else:
        decimal_value = (v / 10.0) * 8191 + 16383
    return int(round(decimal_value)) & 0xFFFF


def tovolts(hexval: int) -> float:
    """Convert 16-bit feedback word to voltage (RT -> BC)."""
    return (hexval / 819.2) - 10.0


def to_line_current(hexval: int) -> float:
    """Convert 16-bit line current feedback word to voltage."""
    return ((hexval / 819.2) - 10.0) / 20.0


def _extract_channel_feedback(all_fb_words: list[int], ch_idx: int) -> list[float]:
    """
    Extract the 4 plotted feedback values for a channel from the 15-word packet:
      [pos_cmd, pos_fb, mi_sensor, line_current]
    - Ch1 (ch_idx 0): words [0, 1, 2, 6]
    - Ch2 (ch_idx 1): words [8, 9, 10, 14]  (word 7 is reserved; 15th word is index 14)
    - Quad Ch3/Ch4 (ch_idx 2, 3): mirrors Ch1/Ch2 via ch_idx % 2
    """
    base = 0 if (ch_idx % 2 == 0) else 8
    return [
        tovolts(all_fb_words[base + 0]),          # Position Command (word 0 / 8)
        tovolts(all_fb_words[base + 1]),          # Position Feedback (word 1 / 9)
        tovolts(all_fb_words[base + 2]),          # MI Sensor Feedback (word 2 / 10)
        to_line_current(all_fb_words[base + 6]),  # Line Current Feedback (word 6 / 14)
    ]


def _save_logs(records: list, num_channels: int, log_dir: str) -> tuple[str, str]:
    """
    Write two tab-separated log files:
      1. Commands file: timestamp + active channel commands (1, 2, or 4 words)
      2. Feedback file: timestamp + all 15 received feedback words
    """
    if not records:
        return "", ""

    os.makedirs(log_dir, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    cmd_filepath = os.path.join(log_dir, f"commands_{num_channels}ch_{timestamp}.txt")
    fb_filepath = os.path.join(log_dir, f"feedback_{num_channels}ch_{timestamp}.txt")

    cmd_headers = COMMAND_HEADERS.get(
        num_channels,
        ["timestamp"] + [f"value{i}" for i in range(1, num_channels + 1)],
    )

    with open(cmd_filepath, "w", encoding="utf-8") as f_cmd:
        f_cmd.write("\t".join(cmd_headers) + "\n")
        for t_val, cmd_hexes, _ in records:
            cols = [f"{t_val:.6f}"] + [f"0x{w:04X}" for w in cmd_hexes[:num_channels]]
            f_cmd.write("\t".join(cols) + "\n")

    with open(fb_filepath, "w", encoding="utf-8") as f_fb:
        f_fb.write("\t".join(FEEDBACK_HEADERS) + "\n")
        for t_val, _, fb_hexes in records:
            w = fb_hexes
            cols = [
                f"{t_val:.6f}",
                f"{tovolts(w[0]):.6f}",   # Word 0 -> Volts
                f"0x{w[1]:04X}",          # Word 1 -> Hex
                f"0x{w[2]:04X}",          # Word 2 -> Hex
                f"0x{w[3]:04X}",          # Word 3 -> Hex
                f"0x{w[4]:04X}",          # Word 4 -> Hex
                f"0x{w[5]:04X}",          # Word 5 -> Hex
                f"0x{w[6]:04X}",          # Word 6 -> Hex
                f"0x{w[7]:04X}",          # Word 7 -> Hex
                f"0x{w[8]:04X}",          # Word 8 -> Hex
                f"0x{w[9]:04X}",          # Word 9 -> Hex
                f"0x{w[10]:04X}",         # Word 10 -> Hex
                f"0x{w[11]:04X}",         # Word 11 -> Hex
                f"0x{w[12]:04X}",         # Word 12 -> Hex
                f"0x{w[13]:04X}",         # Word 13 -> Hex
                f"0x{w[14]:04X}",         # Word 14 -> Hex
            ]
            f_fb.write("\t".join(cols) + "\n")

    return cmd_filepath, fb_filepath


def _compute_channel_voltage(ch_cfg: dict, t: float) -> float:
    """Return command voltage for a channel at time t (0.0V if disabled or past duration)."""
    if not ch_cfg["enabled"] or t > ch_cfg["duration_sec"]:
        return 0.0
    raw = (
        ch_cfg["amp"] * math.sin(2.0 * math.pi * ch_cfg["freq"] * t + ch_cfg["phase_rad"])
        + ch_cfg["offset"]
    )
    return max(-10.0, min(10.0, raw))


def _volts_to_fb_word(volts: float) -> int:
    """Inverse of tovolts() used only for offline simulation fallback."""
    return max(0, min(0xFFFF, int(round((volts + 10.0) * 819.2))))


def _run_single_stream(config: dict, data_queue, stop_event):
    use_hardware = config["use_hardware"]
    cardnum = config["cardnum"]
    rt_addr = config["rt_addr"]
    tx_sub_addr = config.get("tx_sub_addr", TX_SUB_ADDR)
    rx_sub_addr = config.get("rx_sub_addr", RX_SUB_ADDR)

    num_channels = config["num_channels"]
    ch_configs = config["channels"]  # List of dicts, length == num_channels
    dt_sec = config["dt_sec"]
    log_dir = config.get("log_dir", "logs")

    enabled_durations = [c["duration_sec"] for c in ch_configs if c["enabled"]]
    if not enabled_durations:
        data_queue.put(("DONE", ("", "")))
        return
    max_duration = max(enabled_durations)

    controller = None
    records = []
    batch = []
    last_flush = time.perf_counter()
    zero_word = tohex(0.0)  # 0V = 0x3FFF

    try:
        if use_hardware:
            from mil1553_controller import Mil1553Controller

            controller = Mil1553Controller()
            controller.connect(cardnum, rt_addr, tx_sub_addr)

        start_time = time.perf_counter()
        next_tick = start_time

        while not stop_event.is_set():
            t = time.perf_counter() - start_time
            if t > max_duration:
                break

            # 1. Compute command voltage & 16-bit word for each configured channel
            cmd_vs = [_compute_channel_voltage(c, t) for c in ch_configs]
            cmd_words = [tohex(v) for v in cmd_vs]

            # 2. Talk to 1553 hardware (Single: [Ch1, 0V], Dual/Quad: [Ch1, Ch2])
            if use_hardware:
                word1 = cmd_words[0]
                word2 = cmd_words[1] if num_channels >= 2 else zero_word
                controller.send_bc_to_rt(rt_addr, tx_sub_addr, [word1, word2])

                _, rx_words = controller.receive_rt_to_bc(
                    rt_addr, rx_sub_addr, FEEDBACK_WORD_COUNT
                )
                all_fb_words = [
                    int(rx_words[i]) & 0xFFFF if i < len(rx_words) else 0
                    for i in range(FEEDBACK_WORD_COUNT)
                ]
            else:
                # Clean noise-free simulation fallback populating the real 15-word layout
                delayed_t = max(0.0, t - 0.04)
                all_fb_words = [0] * FEEDBACK_WORD_COUNT
                for src_ch in range(min(num_channels, 2)):
                    base = 0 if src_ch == 0 else 8
                    c = ch_configs[src_ch]
                    pos_cmd_v = cmd_vs[src_ch]
                    pos_fb_v = _compute_channel_voltage(c, delayed_t) * 0.96
                    mi_sensor_v = _compute_channel_voltage(c, delayed_t) * 0.90
                    line_curr_raw_v = pos_fb_v * 0.5  # yields scaled current after /20

                    all_fb_words[base + 0] = _volts_to_fb_word(pos_cmd_v)
                    all_fb_words[base + 1] = _volts_to_fb_word(pos_fb_v)
                    all_fb_words[base + 2] = _volts_to_fb_word(mi_sensor_v)
                    all_fb_words[base + 6] = _volts_to_fb_word(line_curr_raw_v)

            # For Quad channel, mirror Ch1 & Ch2 onto Ch3 & Ch4 (i % 2)
            plot_cmd_vs = [cmd_vs[i % 2] for i in range(num_channels)]
            plot_fb_vs = [
                _extract_channel_feedback(all_fb_words, i) for i in range(num_channels)
            ]

            records.append((t, cmd_words, all_fb_words))
            batch.append((t, plot_cmd_vs, plot_fb_vs))

            # 3. Flush batches to GUI ~30 times/sec to avoid IPC overhead
            now = time.perf_counter()
            if (now - last_flush) >= 0.033:
                data_queue.put(("DATA", batch))
                batch = []
                last_flush = now

            # 4. Self-resyncing wait (high-res sleep + short final spin)
            next_tick += dt_sec
            if next_tick < now:
                next_tick = now + dt_sec

            while not stop_event.is_set():
                rem = next_tick - time.perf_counter()
                if rem <= 0:
                    break
                if rem > 0.002:
                    time.sleep(rem - 0.002)

        if batch:
            data_queue.put(("DATA", batch))

    except Exception as e:
        data_queue.put(("ERROR", str(e)))
    finally:
        if controller is not None:
            try:
                controller.disconnect()
            except Exception:
                pass

        log_paths = _save_logs(records, num_channels, log_dir)
        data_queue.put(("DONE", log_paths))


def persistent_worker_loop(cmd_queue, data_queue, stop_event):
    """
    Long-lived background OS process spawned once when SineWaveWindow opens.
    Eliminates Windows multiprocessing spawn delay on Start Streaming.
    """
    data_queue.put(("READY", None))
    while True:
        cmd, payload = cmd_queue.get()
        if cmd == "EXIT":
            break
        elif cmd == "START":
            stop_event.clear()
            _run_single_stream(payload, data_queue, stop_event)