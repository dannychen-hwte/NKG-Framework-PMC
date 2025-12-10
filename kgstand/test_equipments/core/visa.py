"""Control your instruments with Python."""

from logging import getLogger
from typing import Optional

import pyvisa
from pyvisa import Resource

from kgstand.base_exception import FactoryStandBaseException
from kgstand.utils.kgstand_logger import FactoryLogger

logger = getLogger(__name__)


def visa_client_connected(function):
    """Check if visa client is connected."""

    def check_connected(self, *args, **kwargs):
        if self.instr is None:
            logger.info("Connection is no longer alive")
            self.open()
        return function(self, *args, **kwargs)

    return check_connected


class VisaDeviceException(FactoryStandBaseException):
    """A basic Visa Device Exception."""

    pass


class VisaNotConnectedError(FactoryStandBaseException):
    """Visa Device Not Connected."""

    pass


class VisaPlug:
    """A generic interface base class that allows intelligent creation of plugs."""

    def __init__(
        self,
        visa_resource_name: str,
        timeout: int = 0,
        resource_manager: str = "@py",
        write_termination: str = "\n",
        read_termination: str = "\n",
        open_timeout: int = 0,
        logr: Optional[FactoryLogger] = None,
        **kwargs,
    ):
        """Initialise the visa resource via `pyvisa.ResourceManager`.

        Args:
            visa_resource_name: the visa resource path
            timeout: Timeout in seconds for all resource I/O operations. Defaults to 0 - immediate return
            resource_manager: The resource manager to use.
            write_termination: character to use to terminate write operations
            read_termination: character to use to terminate read operations
            open_timeout: If the access_mode parameter requests a lock, this parameter specifies the
                absolute time period (in seconds) that the resource waits to get unlocked before this
                operation returns an error. **This is only needed if you are specifying an access_mode other
                than `no_lock`.**
            logr: logger
        """
        self._res_manager = pyvisa.ResourceManager(resource_manager)
        self._resource_name = visa_resource_name
        self._timeout = timeout * 1000  # ms
        self._write_termination = write_termination
        self._read_termination = read_termination
        self._open_timeout = open_timeout * 1000  # ms
        self._kwargs = kwargs
        self.log = logr if logr else logger
        self._connection: Resource = None
        self.command_queue = []

    def open(self):
        """Open a connection to the visa device."""
        self.close()
        self.log.info(f"Connecting to instrument [{self._resource_name}]")
        self._connection = self._res_manager.open_resource(
            resource_name=self._resource_name,
            open_timeout=self._open_timeout,
            timeout=self._timeout,
            write_termination=self._write_termination,
            read_termination=self._read_termination,
            **self._kwargs,
        )

    def close(self):
        """Close visa device connection."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def write(self, data: str):
        """Write to visa device.

        Args:
            data: the data to be written
        """
        if not self.connected:
            raise VisaNotConnectedError("Open resource connection failed")
        self.log.debug(f"{data} to be written for device class {self.__class__}")
        self._connection.write(data)

    def query(self, data: str) -> str:
        """Shortform command covering write, pause, read.

        Args:
            data (str): the data to be written

        Returns:
            A string containing the data read from the visa device.
        """
        if not self.connected:
            raise VisaNotConnectedError("Open resource connection failed")
        self.log.debug(f"{data} to be written for device class {self.__class__}")
        return self._connection.query(data).strip()

    def read(self) -> str:
        """Return the value read from visa device."""
        return self._connection.read()

    def read_multiple(self, max_count: int = 1, termination: Optional[str] = "") -> str:
        """Read Multiple times.

        This will be helpful in cases where multiple lines are expected to be received in reply of single query.
        For example: MTE Meter provides multiple versioning information in reply of single version query:
                    Command:        VER
                    Response:       VER1=<name><s>#<SN><CR>
                                    VER2=<version><CR>
                                    VER3=<options><CR>
                                    VER4=<date>
        In this case, it will return string like 'VER1=<name><s>#<SN>VER2=V<version>VER3=<options>VER4=<date>'

        Args:
            max_count: Maximum number of times for read operation
            termination: If specified, this will be added at the end of single read operation response
                while concatenated multiple read responses

        Returns:
            Concatenated response of multiple read operations

        Raises:
            VisaNotConnectedError: An error occured accessing the visa device
        """
        if not self.connected:
            raise VisaNotConnectedError("Open resource connection failed")
        data = ""
        try:
            for _ in range(max_count):
                data += self.read() + termination
            self.log.debug(f"Multiple read for device class {self.__class__}: {data}")
        except pyvisa.errors.VisaIOError:
            logger.debug(f"Read multiple operation ends with data: {data}")
        return data

    def get_resource(self) -> Resource:
        """Return the resource instance."""
        return self._connection

    def list_resources(self) -> tuple:
        """Return a tuple containing the available resources."""
        return self._res_manager.list_resources()

    def list_resources_info(self) -> dict:
        """Return a dictionary of information about the resource."""
        return self._res_manager.list_resources_info(query="?*::INSTR")

    @property
    def connected(self) -> bool:
        """Return true if the visa device is connected."""
        return self._connection is not None

    def get_identification(self) -> str:
        """Return the resource identification string."""
        return self.query("*IDN?")

    def clear_status_command(self):
        """Clear all the event registers."""
        self.write("*CLS")

    def reset(self):
        """Restore the instrument to factory default settings."""
        self.write("*RST")

    def wait_to_continue(self):
        """Wait to continue."""
        self.write("*WAI")

    def get_event_status_register(self) -> str:
        """Return the content of the event status register."""
        return self.query("*ESR?")

    def self_test(self) -> str:
        """Run self test."""
        return self.query("*TST?")

    def get_status_byte(self) -> str:
        """Return the status byte."""
        return self.query("*STB?")

    def get_error_status(self) -> str:
        """Return the error status."""
        return self.query("SYST:ERR?")

    def enable_event_status(self):
        """Enable event status."""
        self.write("*ESE")

    def get_event_status_enabled(self) -> str:
        """Return whether or not the event status is enabled."""
        return self.query("*ESE?")

    def set_operation_complete(self):
        """Set operation complete."""
        self.write("*OPC")

    def get_operation_complete(self) -> str:
        """Return whether or not the operation is complete."""
        return self.query("*OPC?")

    def enable_service_request(self):
        """Enable service request."""
        self.write("*SRE")

    def get_service_request_enabled(self) -> str:
        """Return whether or not service request is enabled."""
        return self.query("*SRE?")

    def visa_clear(self):
        """Clear visa."""
        self._connection.clear()
