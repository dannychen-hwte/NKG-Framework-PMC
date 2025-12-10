"""A LabJack T7 wrapper class for kgstand."""

import abc
import logging
from collections import namedtuple
from dataclasses import asdict, dataclass, fields
from enum import Enum
from time import sleep
from typing import List, Optional, Union

from labjack import ljm

from kgstand.base_exception import FactoryStandBaseException

logger = logging.getLogger(__name__)


class FactoryLabJackError(FactoryStandBaseException):
    """Base exception for FactoryLabJack."""

    pass


class LabJackConnection(str, Enum):
    """An enum to represent the different connection types to the labjack."""

    ETHERNET = "ETHERNET"
    USB = "USB"
    WIFI = "WIFI"
    ANY = "ANY"


class LabJackMeta(metaclass=abc.ABCMeta):
    """LabJack implementation base class."""

    @property
    @abc.abstractmethod
    def connected(self) -> bool:
        """Returns True if the LabJack is connected."""
        pass

    @property
    @abc.abstractmethod
    def serial_number(self) -> str:
        """Returns the serial number of the LabJack device."""
        pass

    @property
    @abc.abstractmethod
    def handle_info(self) -> tuple:
        """Returns device type, connection type, serial number, IP address, Port, Max Bytes per MB."""
        pass

    @property
    @abc.abstractmethod
    def ip_address(self) -> str:
        """Returns the ip address of the LabJack device."""
        pass

    @property
    @abc.abstractmethod
    def ljm_version_info(self) -> str:
        """Returns version number of the ljm library."""
        pass

    @abc.abstractmethod
    def ljm_help(self) -> None:
        """Returns the ljm library help documentation to console."""
        pass

    @abc.abstractmethod
    def open(self, connection: LabJackConnection, address: str):
        """Opens the LabJack connection."""
        pass

    @abc.abstractmethod
    def close(self):
        """Closes the LabJack connection."""
        pass

    @abc.abstractmethod
    def e_read_name(self, name: str):
        """Reads a single value from the LabJack."""
        pass

    @abc.abstractmethod
    def e_read_names(self, names: List[str]):
        """Reads a list of values from the LabJack."""
        pass

    @abc.abstractmethod
    def e_read_address(self, address, data_type):
        """Reads a single address value from the LabJack."""
        pass

    @abc.abstractmethod
    def e_write_name(self, name: str, value: Union[int, float]):
        """Writes a single value to the LabJack."""
        pass

    @abc.abstractmethod
    def e_write_names(self, names: List[str], values: List[Union[int, float]]):
        """Writes a list of values to the LabJack."""
        pass

    @abc.abstractmethod
    def e_write_address(self, address, data_type, value):
        """Writes a single address value to the LabJack."""
        pass

    @abc.abstractmethod
    def e_write_name_byte_array(self, name: str, num_bytes: int, data_bytes):
        """Writes a single byte array to the LabJack."""
        pass

    @abc.abstractmethod
    def e_read_name_byte_array(self, name: str, num_bytes: int):
        """Reads a single byte array from the LabJack."""
        pass


class LabJackHardware(LabJackMeta):
    """LabJack implementation class that communicates with real hardware."""

    def __init__(self):
        """Initializes the LabJackHardware class."""
        self.handle = None

    def e_read_name(self, name: str):
        """Reads a single value from the LabJack."""
        return ljm.eReadName(self.handle, name)

    def e_write_name(self, name: str, value: int):
        """Writes a single value to the LabJack."""
        ljm.eWriteName(self.handle, name, value)

    def e_write_names(self, names: List[str], values: List[Union[int, float]]):
        """Writes a list of values to the LabJack."""
        ljm.eWriteNames(self.handle, len(names), names, values)

    def e_read_names(self, names: List[str]):
        """Reads a list of values from the LabJack."""
        return ljm.eReadNames(self.handle, len(names), names)

    def e_read_address(self, address, data_type):
        """Reads a single address value from the LabJack."""
        return ljm.eReadAddress(self.handle, address, data_type)

    def e_write_address(self, address, data_type, value):
        """Writes a single address value to the LabJack."""
        ljm.eWriteAddress(self.handle, address, data_type, value)

    def e_read_name_byte_array(self, name: str, num_bytes: int):
        """Reads a single byte array from the LabJack."""
        return ljm.eReadNameByteArray(self.handle, name, num_bytes)

    def e_write_name_byte_array(self, name: str, num_bytes: int, data_bytes):
        """Writes a single byte array to the LabJack."""
        ljm.eWriteNameByteArray(self.handle, name, num_bytes, data_bytes)

    @property
    def serial_number(self) -> str:
        """Returns the serial number of the LabJack device."""
        return self.e_read_name("SERIAL_NUMBER")

    @property
    def handle_info(self) -> tuple:
        """Returns device type, connection type, serial number, IP address, Port, Max Bytes per MB."""
        return ljm.getHandleInfo(self.handle)

    @property
    def ip_address(self) -> str:
        """Returns the ip address of the LabJack device."""
        return ljm.numberToIP(self.handle_info[3])

    @property
    def ljm_version_info(self) -> str:
        """Returns version number of the ljm library."""
        return ljm.__version__

    @staticmethod
    def ljm_help() -> None:
        """Returns the ljm library help documentation to console."""
        return help(ljm.ljm)

    @property
    def connected(self) -> bool:
        """Returns True if the LabJack is connected."""
        if self.handle:
            try:
                ljm.eReadName(self.handle, "SERIAL_NUMBER")
                return True
            except ljm.LJMError:
                self.handle = None
        return False

    def open(self, connection: LabJackConnection, address: str) -> None:
        """Opens the LabJack connection and returns the handle."""
        self.handle = ljm.openS("T7", connection, address)

    def close(self):
        """Closes the LabJack connection."""
        if self.handle is not None:
            ljm.close(self.handle)
            self.handle = None


class LabJackChannel:
    """Represents a LabJack channel that has both iterable and dictionary support."""

    def __init__(self, channel: str, count: int, postfix: str = "", offset: int = 0):
        """Represents a LabJack channel that has both iterable and dictionary support.

        Args:
            channel: The channel name.
            count: The number of channels.
            postfix: The postfix to append to the channel name.
            offset: The offset to start the channel count.
        """
        self.channel = channel
        self.count = count
        self.postfix = postfix
        self.lst = [f"{self.channel}{n+offset}{self.postfix}" for n in range(0, self.count)]
        self.idx = 0

    def __getitem__(self, key: int) -> str:
        """Returns the channel item requested at key."""
        return self.lst[key]

    def __iter__(self):
        """Returns the iterator."""
        self.idx = 0
        return self

    def __next__(self):
        """Iterable support."""
        try:
            item = self.lst[self.idx]
        except IndexError:
            raise StopIteration
        self.idx += 1
        return item

    def __len__(self) -> int:
        """Returns the length of the channel list."""
        return self.count

    def check(self, channel: int) -> None:
        """Checks the existence of the index of the requested channel."""
        if not (0 <= channel <= self.count - 1):
            raise FactoryLabJackError(f"Make sure {self.channel} to be in between [0,{self.count - 1}]")


class FactoryLabJack:
    """A simple wrapper around the LabJack library with additional logging, property and convenience functions.

    The library has been specifically designed to work with LabJack T7 PRO in combination with CB15/CB37 extension
    boards. FactoryStand by default strongly prefers ETHERNET communications, but USB and WIFI will work.
    LabJack Registers:  https://labjack.com/support/datasheets/t-series/digital-io#usage

    Note:
        This class implements context management so with statements will work. Ex:
            with FactoryLabJack() as lb:
                lb.dio_write(lb.DIO_F, 0, True)
    """

    DAC_VOLTAGE_LIMIT_RANGE = 0, 5
    DIO_STATE_REG = 2800
    DIO_DIRECTION_REG = 2850
    DIO_INHIBIT_REG = 2900
    DIO_INHIBIT_MASK = 0x7FFFFF
    CORE_FREQ = 80000000
    DAC = LabJackChannel("DAC", 2)
    AIN = LabJackChannel("AIN", 14)
    DIO_F = LabJackChannel("FIO", 8)
    DIO_M = LabJackChannel("MIO", 3)
    DIO_E = LabJackChannel("EIO", 8)
    DIO_C = LabJackChannel("CIO", 4)
    DIO_DICT = {"F": DIO_F, "M": DIO_M, "E": DIO_E, "C": DIO_C}
    DI0_EF_CLOCK = LabJackChannel("DIO_EF_CLOCK", 3)
    DIO_EF = LabJackChannel("DIO", 23, "_EF")  # FIO 0-22
    DIO_EF_PWM = LabJackChannel("DIO", 6, "_EF")  # FIO 0-5
    DIO_EF_HIGH_SPEED_COUNTER = LabJackChannel("DIO", 4, "_EF", 16)  # CIO 0-3
    EF_CLOCK_DIVISOR = (1, 2, 4, 8, 16, 32, 64, 256)  # Excludes 128
    DIO_EF_INDEX = {"pwm_out": 0, "pwm_in": 5, "high_speed_counter": 7}
    PWM_INFO = namedtuple("PWM_Status", "Duty_Cycle Frequency")
    DIO_OFFSET = {
        DIO_F: 0,
        DIO_E: DIO_F.count,
        DIO_C: DIO_E.count + DIO_F.count,
        DIO_M: DIO_C.count + DIO_E.count + DIO_F.count,
    }

    def __init__(
        self,
        connection: Optional[Union[str, LabJackConnection]] = LabJackConnection.ETHERNET,
        address: str = "10.6.6.2",
        labjack: Optional[LabJackMeta] = None,
    ):
        """Initializes the FactoryLabJack class.

        If labjack is not provided, a new LabJackHardware instance will be created and used.

        Args:
            connection: The connection type to the LabJack.
            address: The address of the LabJack.
            labjack: The LabJack instance to use.
        """
        if isinstance(connection, str):
            try:
                connection = LabJackConnection[connection.upper()]
            except KeyError:
                # pylint: disable=E1101
                raise FactoryLabJackError(
                    f"Expected one of {LabJackConnection._member_names_}, " f"found {connection}"
                ) from None
        self.connection = connection
        self.address = address
        self.labjack = labjack

    def connect(self):
        """Connects to the LabJack."""
        if self.labjack is None:
            self.labjack = LabJackHardware()
        self.labjack.open(self.connection, self.address)
        logger.debug(f"LabJack connection established: ({self.labjack.handle_info})")

    def close_handle(self):
        """Deprecated method that disconnects from the labjack."""
        logger.warning("close_handle method is deprecated, please use the disconnect method instead.")
        self.disconnect()

    def disconnect(self):
        """Disconnects from the LabJack."""
        if getattr(self, "labjack", None) is not None:
            self.labjack.close()

    def __enter__(self):
        """Returns the context manager."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Closes the LabJack connection on context block exit."""
        self.disconnect()

    def __del__(self):
        """Closes the LabJack connection on object deletion."""
        self.disconnect()

    @property
    def dio_count(self):
        """Returns the number of the DIOs present on the LabJack."""
        total = 0
        for el in self.DIO_OFFSET.keys():
            total += el.count
        return total

    def soft_reset(self, ticks: int):
        """Performs a system reboot triggered by software.

        Documentation: https://labjack.com/support/datasheets/t-series/hardware-overview

        Args:
           ticks: 50ms interval ticks before resetting device.
        """
        base_value = 0x4C4A0000  # Value found in SYSTEM_REBOOT section of link above
        register_cmd_value = base_value + ticks
        self.labjack.e_write_name("SYSTEM_REBOOT", register_cmd_value)

    def _read_function(self, channel: str) -> float:
        """LJM channel voltage read function."""
        lj_read = self.labjack.e_read_name(channel)
        logger.debug(f"LabJACK read on {channel}: {lj_read}")
        return lj_read

    def ai_read(self, channel: int) -> float:
        """Returns the float voltage read back from the AI channel."""
        self.AIN.check(channel)
        return self._read_function(self.AIN[channel])

    def ao_read(self, channel: int) -> float:
        """Returns the float voltage read back from the AO channel."""
        self.DAC.check(channel)
        return self._read_function(self.DAC[channel])

    def ao_write(self, channel: int, value: float) -> None:
        """Write voltage to channel.

        Args:
            channel: valid AO channel number
            value: desired voltage
        """
        self.DAC.check(channel)
        low, high = self.DAC_VOLTAGE_LIMIT_RANGE
        if not (low <= value <= high):
            raise FactoryLabJackError(f"Make sure {channel} value to be in between [{low},{high}], currently {value}")
        self.labjack.e_write_name(f"{self.DAC.channel}{channel}", value)

    def dio_read(self, dio_type: LabJackChannel, channel: int) -> bool:
        """Sets the channel to input and reads its digital IO state."""
        if dio_type not in self.DIO_OFFSET:
            raise FactoryLabJackError(f"Expected DIO type {self.DIO_OFFSET.keys()}, found {channel} in DIO read")
        dio_type.check(channel)
        return bool(self._read_function(dio_type[channel]))

    def dio_write(self, dio_type: LabJackChannel, channel: int, value: bool) -> None:
        """Writes the DO if value is provided to bidirectional DIO. Caller uses safe dio read to confirm if needed."""
        if dio_type not in self.DIO_OFFSET:
            raise FactoryLabJackError(f"Expected DIO type {self.DIO_OFFSET.keys()} with [T,F], found {channel}/{value}")
        dio_type.check(channel)
        logger.debug(f"writing {dio_type.channel}{channel} = {int(value)}")
        self.labjack.e_write_name(f"{dio_type.channel}{channel}", value)
