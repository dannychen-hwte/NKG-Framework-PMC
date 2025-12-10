"""Support bk 5491b."""
import logging
import time

from kgstand.test_equipments.core.visa import VisaPlug

class BK5491B(VisaPlug):
    def __init__(
        self,
        visa_resource_name: str,
        timeout: int = 0,
        resource_manager: str = "@py",
        write_termination: str = "\r\n",
        read_termination: str = "\n",
        *args,
        **kwargs,
    ):
        """Initialise BK DM Meter."""
        if resource_manager != "@mock":
            visa_resource_name = f"ASRL{visa_resource_name}::INSTR"
        self.visa_resource_name = visa_resource_name
        super().__init__(
            visa_resource_name=visa_resource_name,
            write_termination=write_termination,
            read_termination=read_termination,
            timeout=timeout,
            resource_manager=resource_manager,
            *args,
            **kwargs,
        )
    def set_remote_mode(self):
        self.write("*RST")

    def set_voltage_mode(self):
        self.write("FUNC VOLT:AC")
        self.write(":VOLTage:AC:RANG:AUTO ON")

    def get_meas_voltage(self):
        return self.query("FETC?")

    def get_device_info(self):
        return self.query("*IDN?")
