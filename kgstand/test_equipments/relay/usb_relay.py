import hid
#import time

class USBRelayController:
    VENDOR_ID = 0x16C0
    PRODUCT_ID = 0x05DF

    CMD_ON = 0xFF
    CMD_OFF = 0xFD
    CMD_ALL_ON = 0xFE
    CMD_ALL_OFF = 0xFC

    def __init__(self):
        self.device = None

    def connect(self):
        """ open USB Relay """
        self.device = hid.device()
        self.device.open(self.VENDOR_ID, self.PRODUCT_ID)
        return True

    def close(self):
        if self.device:
            self.device.close()
            self.device = None

    def _send_cmd(self, cmd_byte, channel=0):
        """
        cmd_byte: (ON/OFF)
        channel:1-4, None=All
        """
        report = [0] * 8
        report[1] = cmd_byte
        report[2] = channel
        self.device.send_feature_report(report)

    def set_relay(self, channel=None, state="ON"):
        """
        channel: 1~8，None for all
        state: "ON" or "OFF"
        """
        state = state.upper()
        if state not in ("ON", "OFF"):
            raise ValueError("state must 'ON' or 'OFF'")

        if channel is None:
            cmd = self.CMD_ALL_ON if state == "ON" else self.CMD_ALL_OFF
            self._send_cmd(cmd, 0)
        else:
            if not (1 <= channel <= 8):
                raise ValueError("channel must 1~8")
            cmd = self.CMD_ON if state == "ON" else self.CMD_OFF
            self._send_cmd(cmd, channel)

"""
if __name__ == "__main__":
    ctrl = USBRelayController()
    try:
        ctrl.connect()
        print("Device connected.")

        print("開啟通道 1")
        ctrl.set_relay(1, "ON")
        time.sleep(1)

        print("關閉通道 1")
        ctrl.set_relay(1, "OFF")
        time.sleep(1)

        print("全部開啟")
        ctrl.set_relay(None, "ON")
        time.sleep(1)

        print("全部關閉")
        ctrl.set_relay(None, "OFF")

    finally:
        ctrl.close()
        print("Device closed.")
"""