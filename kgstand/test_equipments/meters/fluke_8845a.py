"""Support fluke 8845A."""
import logging
import telnetlib
import time

from kgstand.test_equipments.core.visa import VisaPlug


class Fluke8845ATelnet:
    def __init__(self, address: str, port: int = 3490, timeout: int = 5):
        self.address = address
        self.port = port
        self.timeout = timeout
        self.telnet_connection = None
        self.connect_telnet()

    def connect_telnet(self):
        try:
            self.telnet_connection = telnetlib.Telnet(self.address, self.port, self.timeout)
            logging.info(f"Connected to {self.address} via Telnet.")
        except Exception as e:
            logging.error(f"Telnet connection to {self.address} failed: {e}")
            self.telnet_connection = None

    def set_remote_mode(self):
        self.telnet_connection.write(b"SYST:REM\r\n")

    def clear_status(self):
        self.telnet_connection.write(b"*cls\r\n")

    def query_voltage(self) -> str:
        self.telnet_connection.write(b"MEAS:VOLT:DC? 10\r\n")
        time.sleep(0.3)
        return self.telnet_connection.read_eager().decode('ascii').replace('\r\n', '')


class Fluke8845A(VisaPlug):

    def set_remote_mode(self):
        self.write("SYST:REM")

    def get_meas_voltage(self):
        return self.query("MEAS:VOLT:DC? 10")
