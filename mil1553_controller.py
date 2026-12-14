from btidriver import bticard, bti1553, DriverError, DeviceHandle

MAX_CORES = 4
MAX_CHANNELS = 32


class Mil1553Controller:
    def __init__(self):
        self.cardnum: int = 0
        self.rt_addr: int = 1
        self.sub_addr: int = 1

        self.hCard = DeviceHandle(0)
        self.hCore = DeviceHandle(0)
        self.corenum = 0
        self.channum = 0
        self.is_connected = False

    def set_config(self, cardnum: int, rt_addr: int, sub_addr: int):
        """Store active Device, RT, and Sub-Address globally for all GUIs."""
        self.cardnum = cardnum
        self.rt_addr = rt_addr
        self.sub_addr = sub_addr

    def connect(self, cardnum: int, rt_addr: int, sub_addr: int):
        """Save config, open the selected card, and start BC mode."""
        if self.is_connected:
            self.disconnect()

        self.set_config(cardnum, rt_addr, sub_addr)
        self.hCard = bticard.CardOpen(self.cardnum)

        chanfound = False
        for corenum in range(MAX_CORES):
            try:
                hCore = bticard.CoreOpen(corenum, self.hCard)
            except DriverError:
                break

            for channum in range(MAX_CHANNELS):
                if bti1553.ChIs1553(channum, hCore):
                    self.hCore = hCore
                    self.corenum = corenum
                    self.channum = channum
                    chanfound = True
                    break

            if chanfound:
                break

        if not chanfound:
            bticard.CardClose(self.hCard)
            raise RuntimeError(f"No MIL-STD-1553 channels found on Device {self.cardnum}.")

        bticard.CardReset(self.hCore)
        bti1553.BCConfig(bti1553.BCCFG1553_DEFAULT, self.channum, self.hCore)
        bti1553.BCSchedFrame(1000, self.channum, self.hCore)
        bticard.CardStart(self.hCore)
        self.is_connected = True

    def disconnect(self):
        """Stop and close the card safely."""
        if self.is_connected:
            bticard.CardStop(self.hCore)
            bticard.CardClose(self.hCard)
            self.is_connected = False

    def _check_bus_errors(self, msg, rt_addr: int | None = None):
        rt = self.rt_addr if rt_addr is None else rt_addr
        if msg.errflags & bti1553.MSGERR1553_NORESP:
            raise TimeoutError(f"No response from RT {rt} (errflags: 0x{msg.errflags:04X}).")
        if msg.errflags & bti1553.MSGERR1553_ANYERR:
            raise RuntimeError(f"Bus error receiving RT response (errflags: 0x{msg.errflags:04X}).")

    def send_bc_to_rt(self, rt_addr: int, sub_addr: int, data: list[int]) -> int:
        """BC-to-RT using explicit RT, Sub-Address, and data word list. Returns RT status word."""
        if not self.is_connected:
            raise RuntimeError("1553 card is not connected. Connect from the Home Page first.")

        word_count = len(data)
        if not (1 <= word_count <= 32):
            raise ValueError("Data length must be between 1 and 32 words.")

        packed_wc = 0 if word_count == 32 else word_count

        msg = bti1553.XMITFIELDS1553()
        msg.ctrlflags = bti1553.MSGCRT1553_BCRT
        msg.cwd1 = bti1553.ValPackCWD(rt_addr, 0, sub_addr, packed_wc)
        msg.data = list(data)

        bti1553.BCTransmitMsg(msg, self.channum, self.hCore)
        self._check_bus_errors(msg, rt_addr)
        return msg.swd1

    def receive_rt_to_bc(self, rt_addr: int, sub_addr: int, word_count: int = 32) -> tuple[int, list[int]]:
        """RT-to-BC using explicit RT, Sub-Address, and word count. Returns (status_word, data_list)."""
        if not self.is_connected:
            raise RuntimeError("1553 card is not connected. Connect from the Home Page first.")

        if not (1 <= word_count <= 32):
            raise ValueError("word_count must be between 1 and 32.")

        packed_wc = 0 if word_count == 32 else word_count

        msg = bti1553.XMITFIELDS1553()
        msg.ctrlflags = bti1553.MSGCRT1553_BCRT
        msg.cwd1 = bti1553.ValPackCWD(rt_addr, 1, sub_addr, packed_wc)

        bti1553.BCTransmitMsg(msg, self.channum, self.hCore)
        self._check_bus_errors(msg, rt_addr)
        return msg.swd1, list(msg.data[:word_count])
