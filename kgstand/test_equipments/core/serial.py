from logging import getLogger
from typing import Optional
import re
import time
import serial

logger = getLogger(__name__)
class SerialConsole:
    """Wrapper for sending and getting data from a serial device.

    Makes some simple assumptions so that it is easy to use and only deals in
    strings.  All reads and writes are retried in the event there is a
    communication problem with the serial device.
    """

    def __init__(self, device: str, baud: int = 115200):
        """Init method.

        Args:
            device (str): string of the device node (usually COM1)
            baud (int): default 115200
        """
        self.device = device
        self.baud = baud
        self.serial = None

    def open(self) -> bool:
        """Opens the port.

        Returns:
            bool: True if the port successfully opens, False if not.
        """
        try:
            self.serial: serial.Serial = serial.Serial(
                port=self.device,
                baudrate=self.baud,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                rtscts=False,
                dsrdtr=False
            )
            if not self.serial.is_open:
                self.serial.open()
        except serial.SerialException as e:
            logger.error(f"Failed trying to open serial port, Error: {e}")
            return False
        return True

    def close(self):
        """Close port immediately."""
        self.serial.close()

    def write(self, data: str, timeout: int = 1000) -> int:
        """Reads the data available at the serial port.

        Args:
            data (str): Data to write to the port
            timeout (int): The serial timeout parameter

        Returns:
            int: Number of bytes written
        """
        data = bytearray(data.encode("UTF-8"))
        self.serial.timeout = timeout

        try:
            ret = self.serial.write(data)
        except serial.SerialTimeoutException as e:
            logger.error(f"Timeout writing to serial port, Error: '{e}'")
            return 0
        return ret

    def read(self, timeout: int = 1000) -> Optional[str]:
        """Reads the data available at the serial port.

        Args:
            timeout (int): The serial timeout parameter

        Returns:
            Optional[str]: Reply string from the connected serial device
        """
        self.serial.timeout = timeout

        try:
            return self.serial.read(self.serial.in_waiting).decode("UTF-8", "ignore")
        except serial.SerialTimeoutException as e:
            logger.error(f"Timeout trying to read serial port, Error: '{e}'")
        return None

    def read_until(self, expected: str = "\n", timeout: int = 1000) -> Optional[str]:
        """Reads the data available at the serial port, reads until it finds the character specified.

        Args:
            expected (str): Termination character
            timeout (int): The serial timeout parameter

        Returns:
            Optional[str]: Reply string from the connected serial device
        """
        self.serial.timeout = timeout

        try:
            return self.serial.read_until(expected.encode("UTF-8")).decode("UTF-8", "ignore")
        except serial.SerialTimeoutException as e:
            logger.error(f"Timeout trying to read serial port, Error: '{e}'")
        return None

    def query(self, data: str, timeout: int = 1000) -> Optional[str]:
        """Writes a command to the serial device then reads the returns the reply.

        Args:
            data (str): Command to send to the serial device
            timeout (int): The serial timeout parameter

        Returns:
            Optional[str]: Reply string from the connected serial device
        """
        self.write(data, timeout)
        return self.read(timeout)

    def query_until(self, data: str, expected: str = "\n", timeout: int = 1000) -> Optional[str]:
        """Writes a command to the serial device then reads the returns the reply.

        Args:
            data (str): Command to send to the serial device
            expected (str):
            timeout (int): The serial timeout parameter

        Returns:
            Union[str, None]: Reply string from the connected serial device
        """
        self.write(data, timeout)
        return self.read_until(expected, timeout)
    
    def read_until_text(self, target_text: str, timeout: int = 1000) -> Optional[str]:
        """Read until a specific string of text appears (not just a single character)）"""
        self.serial.timeout = timeout / 1000  # 轉換為秒
        buffer = ""
        start_time = time.time()
        
        try:
            while time.time() - start_time < (timeout / 1000):
                if self.serial.in_waiting:
                    data = self.serial.read(self.serial.in_waiting).decode("UTF-8", "ignore")
                    buffer += data
                    if target_text in buffer:
                        return buffer
                time.sleep(0.2)  # 小延遲避免CPU過載
        except serial.SerialTimeoutException as e:
            logger.error(f"Timeout reading until text '{target_text}', Error: '{e}'")
        return None

    def extract_data_after_text(self, command: str, marker_text: str, line_index: int = 1, timeout: int = 1000) -> Optional[str]:
        """Extract the data after the specific text after sending the command"""
        self.write(command, timeout)
        response = self.read_until_text(marker_text, timeout)
        if response:
            marker_index = response.find(marker_text)
            if marker_index != -1:
                res = response[marker_index + len(marker_text):]
                lines = res.strip().split('\n')
                if len(lines) > line_index:
                    return lines[line_index].strip()
        return None

    def wait_prompt(self, prompt_pattern: str, timeout: int = 1000, use_regex: bool = False) -> bool:
        """Wait for a specific prompt to appear"""
        self.serial.timeout = 0.1  # 短timeout進行polling
        start_time = time.time()
        
        try:
            while time.time() - start_time < (timeout / 1000):
                if self.serial.in_waiting:
                    line = self.serial.readline().decode("UTF-8", "ignore").strip()
                    if line:  # 只處理非空行
                        logger.info(f"Data received: {line.strip()}")
                        if use_regex:
                            if re.search(prompt_pattern, line):
                                return True
                        else:
                            if prompt_pattern in line:
                                return True
                time.sleep(0.01)
        except serial.SerialTimeoutException:
            pass
        return False

    def query_and_extract(self, command: str, marker_text: str, timeout: int = 1000) -> Optional[str]:
        """Combined function: send a command, wait for specific text, and then extract the following data"""
        return self.extract_data_after_text(command, marker_text, timeout)
    
    def query_and_extract_line(self, command: str, line_index: int = 1, timeout: int = 1000) -> Optional[str]:
        """Send instructions and extract data from the specified row
        
        Args:
            command: Command to send
            line_index: The row number to extract (0 for the first row, 1 for the second row, and so on)
            timeout: Timeout
        
        Returns:
            The content of the specified line, removing leading and trailing blanks
        """
        response = self.query(command, timeout)
        if response:
            lines = response.strip().split('\n')
            if len(lines) > line_index:
                return lines[line_index].strip()
        return None
    
    def clean_query(self, command: str, line_index: int = 1, timeout: int = 1000) -> Optional[str]:
        """Send the command after clearing the buffer"""
        self.serial.reset_input_buffer()
        self.write(command, timeout, use_char_delay=True, char_delay=0.005)
        time.sleep(0.2)
        response = self.read(timeout)
        if response:
            lines = response.strip().split('\n')
            if len(lines) > line_index:
                return lines[line_index].strip()
        return response
    
    def send_ctrl_c(self, timeout: int = 1000) -> int:
        """Sends a Ctrl+C (SIGINT) interrupt signal.

        Args:
            timeout (int): Write timeout.

        Returns:
            int: Number of bytes written.
        """
        ctrl_c = chr(3)  # Ctrl+C 對應 ASCII 3
        logger.info("Sending Ctrl+C interrupt signal")
        return self.write(ctrl_c, timeout)

    def interrupt_and_wait_prompt(self, prompt: str = "#", timeout: int = 5000) -> bool:
        """Send Ctrl+C and wait for the prompt to appear.

        Args:
            prompt (str): Expected prompt.
            timeout (int): Waiting timeout.

        Returns:
            bool: Whether the interrupt was successful and the prompt was displayed.
        """
        self.send_ctrl_c()
        return self.wait_prompt(prompt, timeout)
    
    def send_command_with_delay(self, command: str, char_delay: float = 0.01, add_newline: bool = True) -> int:
        """逐字符發送指令，每個字符間加延遲
        
        Args:
            command (str): 要發送的指令
            char_delay (float): 每個字符間的延遲（秒）
            add_newline (bool): 是否自動添加換行符
            
        Returns:
            int: 發送的總字節數
        """
        try:
            total_bytes = 0
            
            # 逐字符發送
            for char in command:
                byte_data = char.encode('utf-8')
                bytes_written = self.serial.write(byte_data)
                total_bytes += bytes_written
                time.sleep(char_delay)
            
            # 添加換行符（如果需要）
            if add_newline and not command.endswith('\n'):
                newline_bytes = self.serial.write(b'\n')
                total_bytes += newline_bytes
            
            logger.debug(f"Sent command with delay: '{command}' ({total_bytes} bytes)")
            return total_bytes
            
        except Exception as e:
            logger.error(f"Error sending command with delay: {e}")
            return 0

    def write(self, data: str, timeout: int = 1000, use_char_delay: bool = False, char_delay: float = 0.01) -> int:
        """寫入數據到串口
        
        Args:
            data (str): 要寫入的數據
            timeout (int): 超時時間（毫秒）
            use_char_delay (bool): 是否使用字符延遲
            char_delay (float): 字符間延遲時間（秒）
            
        Returns:
            int: 寫入的字節數
        """
        if use_char_delay:
            return self.send_command_with_delay(data, char_delay, add_newline=False)
        else:
            # 原有的寫入方法
            data_bytes = bytearray(data.encode("UTF-8"))
            self.serial.timeout = timeout
            
            try:
                return self.serial.write(data_bytes)
            except serial.SerialTimeoutException as e:
                logger.error(f"Timeout writing to serial port, Error: '{e}'")
                return 0