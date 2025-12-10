import serial
import time

class WS1608RelayController:
    def __init__(self, port, baudrate=38400, timeout=2):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.ser = None

    def connect(self, expected_id_prefix="WS-"):
        """check ID"""
        self.ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
        device_id = self._send_command(":20IDN\r")
        if not device_id.startswith(expected_id_prefix):
            self.ser.close()
            self.ser = None
            raise ConnectionError(f"Read device ID failed: {device_id}")
        return device_id

    def close(self):
        """connection close"""
        if self.ser and self.ser.is_open:
            self.ser.close()

    def _send_command(self, cmd):
        """send command and return ack"""
        if not self.ser or not self.ser.is_open:
            raise ConnectionError("connection failed")
        self.ser.write(cmd.encode('ascii'))
        time.sleep(0.05)
        response = self.ser.read_all().decode('ascii', errors='ignore').strip()
        return response

    def set_relay(self, channel=None, state="ON"):
        """
        relay on/off control
        channel: 1~8 single,None for All relay
        state: True=open, False=class
        """
        actual_channel=0
        state = state.upper()
        if state not in ("ON", "OFF"):
            raise ValueError("state must 'ON' or 'OFF'")
            
        if channel is None:
            value = 0xFF if state == "ON" else 0x00
            return self._send_command(f":20SALL{value:02X}\r")
        else:
            if not 1 <= channel <= 8:
                raise ValueError("channel range 1~8")

            actual_channel = channel-1
            if state == "ON":
                return self._send_command(f":20SCH{actual_channel:02X}\r")
            else:
                return self._send_command(f":20CCH{actual_channel:02X}\r")

    def toggle_relay(self, channel):
        """
        toggle relay state (0=close, 1=open → reverse)
        """
        if not 1 <= channel <= 8:
            raise ValueError("channel range 1~8")
        actual_channel = channel-1
        states = self.read_relay_status()
        current_state = states[actual_channel]
        new_state = not bool(current_state)
        return self.set_relay(actual_channel, new_state)

    def read_relay_status(self):
        """read all status (0=close,1=open)"""
        resp = self._send_command(":20RDO\r")
        try:
            val = int(resp, 16)
            return [(val >> i) & 1 for i in range(8)]
        except ValueError:
            raise RuntimeError(f"read status failed: {resp}")

    def read_input_status(self):
        """read all input status (list[8],0=Low,1=High)"""
        resp = self._send_command(":20RDI\r")
        try:
            val = int(resp, 16)
            return [(val >> i) & 1 for i in range(8)]
        except ValueError:
            raise RuntimeError(f"input status read failed: {resp}")

    def read_input_channel_status(self, channel):
        """read specific channel input status (channel: 1-8, return: 0=Low, 1=High)"""
        if not (1 <= channel <= 8):
            raise ValueError(f"channel must be 1-8, got {channel}")
        
        resp = self._send_command(":20RDI\r")
        try:
            val = int(resp, 16)
            return (val >> channel-1) & 1
        except ValueError:
            raise RuntimeError(f"input status read failed: {resp}")


"""
if __name__ == "__main__":
    rc = RS232RelayController(port="COM4")  # 修改成你的 COM Port
    try:
        device_id = rc.connect()
        print(f"已連線至裝置: {device_id}")

        # 單一開關
        print("開 Relay0:", rc.set_relay(0, True))
        time.sleep(1)
        print("關 Relay0:", rc.set_relay(0, False))

        # 全部開關
        print("全開:", rc.set_relay(True))
        time.sleep(1)
        print("全關:", rc.set_relay(False))

        # 切換 Relay3 狀態
        print("切換 Relay3:", rc.toggle_relay(3))

        # 狀態讀取
        print("目前繼電器狀態:", rc.read_relay_status())
        print("目前輸入狀態:", rc.read_input_status())

    finally:
        rc.close()
"""