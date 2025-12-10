"""Classes related to the BKDMM family."""

from enum import Enum

from kgstand.test_equipments.core.visa import VisaDeviceException, VisaPlug


class BKDMMCommandExecutionError(VisaDeviceException):
    """Exception raised in case of BKDMM error."""

    pass


class BKDMMFunction(Enum):
    """BKDMM subsystem functions."""

    VOLTAGE_AC = "VOLT:AC"
    VOLTAGE_DC = "VOLT:DC"
    CURRENT_AC = "CURR:AC"
    CURRENT_DC = "CURR:DC"
    RESISTANCE = "RES"
    FREQUENCY = "FREQ"
    PERIOD = "PER"

    def __str__(self):  # noqa: D105
        return str(self.value)


class BKDMMCommands(Enum):
    """BKDMM subsystem commands."""

    DISPLAY = "DISP"
    FUNCTION = "FUNC"
    VOLTAGE = "VOLT"
    CURRENT = "CURR"
    NPLCYCLES = "NPLC"
    AUTORANGE = "RANG:AUTO"
    RANGE = "RANG"
    REFERENCE = "REF"
    STATE = "STAT"
    THRESHOLD = "THR"
    ACQUIRE = "ACQ"
    FETCH = "FETC"

    """BKDMMeter commands"""

    def __str__(self):  # noqa: D105
        return str(self.value)


class BKDMMVoltageDCRange(Enum):
    """Reference values for voltage DC subsystem measurement range."""

    RANGE_0 = 0
    RANGE_0_2 = 0.2
    RANGE_2 = 2
    RANGE_20 = 20
    RANGE_200 = 200
    RANGE_DC_MAX = 1000


class BKDMMVoltageACRange(Enum):
    """Reference values for voltage AC subsystem measurement range."""

    RANGE_0 = 0
    RANGE_0_2 = 0.2
    RANGE_2 = 2
    RANGE_20 = 20
    RANGE_200 = 200
    RANGE_AC_MAX = 750


class BKDMMNPLCycles(Enum):
    """Reference values for current subsystem measurement range."""

    RANGE_0_1 = 0.1
    RANGE_1 = 1
    RANGE_10 = 10


class BKDMMBool(Enum):
    """Reference values for BKDMM bool values."""

    ON = "ON"
    ONE = "1"
    OFF = "OFF"
    ZERO = "0"

    def __str__(self):  # noqa: D105
        return str(self.value)


def is_approximately_equal(value: float, ref_val: float, tolerance: float = 1e-6) -> bool:
    """Check if provided float values are of same range.

    Args:
        value (float): original value to be compared
        ref_val (float): reference value to be compared with
        tolerance (float): Tolerance in comparison

    Returns:
        bool: True if float values are equal with in tolerance otherwise false
    """
    return abs(value - ref_val) < tolerance


class BKDMMeter(VisaPlug):
    r"""Driver for BK digital multimeter (BKDMM) family.

    This class has been specifically designed for BKDMM 2813E and 5491B models.
    Device controlled by SCPI commands sent using Visa communication session. See VisaPlug class for pre-implemented
    SCPI commands like '*IDN?', '*RST', '*STB?', etc.

    Args:
     visa_resource_name (str): The visa resource path.
     timeout (int): The timeout in seconds.
     resource_manager (str): The resource manager to use.
     write_termination (str): Indicates end of write, defaults to '\r\n'.
     read_termination (str): Indicates end of response, defaults to '\n'.

    Resources:
        The full manual can be found at:
            https://bkpmedia.s3.us-west-1.amazonaws.com/downloads/manuals/en-us/2831E_5491B_manual.pdf
    """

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

    def set_display(self, enable: bool):
        """Sets display subsystem state.

        Args:
            enable(bool): True to enable display or False to disable display subsystem state.
        """
        self.write(f":{BKDMMCommands.DISPLAY}:ENABle {BKDMMBool.ON if enable else BKDMMBool.OFF}")

    def get_display(self) -> bool:
        """Gets display subsystem state.

        Returns:
            bool: True if display is enabled otherwise False.
        """
        return self.query(f":{BKDMMCommands.DISPLAY}:ENABle?") in [BKDMMBool.ON.value, BKDMMBool.ONE.value]

    def set_function(self, subsystem: BKDMMFunction):
        """Set the measurement subsystem function.

        Args:
            subsystem(BKDMMFunction): Measurement subsystem function

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(
                f"{subsystem} is an invalid data type, " f"volt_mode requires BKDMMFunction."
            )

        return self.write(f":{BKDMMCommands.FUNCTION} {subsystem}")

    def get_function(self) -> BKDMMFunction:
        """Return the configured measurement function.

        Returns:
            BKDMMFunction: Measurement Function setting.
        """
        return BKDMMFunction(self.query(f":{BKDMMCommands.FUNCTION}?").upper())

    def set_nplcycles(self, subsystem: BKDMMFunction, nplcycles: BKDMMNPLCycles):
        """Set NPLCycles for the provided subsystem function.

        Args:
            subsystem(BKDMMFunction): Subsystem function
            nplcycles(BKDMMNPLCycles): NPLCycles setting.

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function or NPLCycles specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        if not isinstance(nplcycles, BKDMMNPLCycles):
            raise BKDMMCommandExecutionError(f"{nplcycles} is an invalid data type, nplcycles requires BKDMMNPLCycles.")

        self.write(f":{subsystem}:{BKDMMCommands.NPLCYCLES} {nplcycles.value}")

    def get_nplcycles(self, subsystem: BKDMMFunction) -> BKDMMNPLCycles:
        """Get NPLCycles values for the provided subsystem function.

        Args:
            subsystem(BKDMMFunction): Subsystem function

        Returns:
            BKDMMNPLCycles: NPLCycles setting.

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        return BKDMMNPLCycles(float(self.query(f":{subsystem}:{BKDMMCommands.NPLCYCLES}?")))

    def set_range(self, subsystem: BKDMMFunction, range_val: float):
        """Set the measurement range for specified subsystem function.

        Args:
           subsystem(BKDMMFunction): Subsystem functions
           range_val(float): measurement range value

        Raises:
           BKDMMCommandExecutionError: Invalid subsystem function or range value specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        if subsystem is BKDMMFunction.VOLTAGE_AC and not any(
            is_approximately_equal(range_val, val.value) for val in BKDMMVoltageACRange
        ):
            range_list = [member.value for member in BKDMMVoltageACRange]
            raise BKDMMCommandExecutionError(
                f"Unacceptable measurement range Value {range_val} expected between " f"{range_list}."
            )

        if subsystem is BKDMMFunction.VOLTAGE_DC and not any(
            is_approximately_equal(range_val, val.value) for val in BKDMMVoltageDCRange
        ):
            range_list = [member.value for member in BKDMMVoltageDCRange]
            raise BKDMMCommandExecutionError(
                f"Unacceptable measurement range Value {range_val} expected between " f"{range_list}."
            )

        if subsystem is BKDMMFunction.CURRENT_AC and not 0 <= range_val < 20:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {range_val} expected between 0 to 20.")

        if subsystem is BKDMMFunction.CURRENT_DC and not -20 <= range_val < 20:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {range_val} expected between -20 to 20.")

        if subsystem is BKDMMFunction.RESISTANCE and not 0 <= range_val < 20e6:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {range_val} expected between 0 to 20e6.")

        if subsystem in [BKDMMFunction.FREQUENCY, BKDMMFunction.PERIOD] and not 0 <= range_val < 1010:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {range_val} expected between 0 to 1010.")

        if subsystem in [BKDMMFunction.FREQUENCY, BKDMMFunction.PERIOD]:
            self.write(
                f":{subsystem}:{BKDMMCommands.THRESHOLD}:{BKDMMCommands.VOLTAGE}:" f"{BKDMMCommands.RANGE} {range_val}"
            )
        else:
            self.write(f":{subsystem}:{BKDMMCommands.RANGE} {range_val}")

    def get_range(self, subsystem: BKDMMFunction) -> float:
        """Get the measurement range for specified subsystem function.

        Args:
           subsystem(BKDMMFunction): Subsystem functions

        Returns:
           float: measurement range value

        Raises:
           BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        return float(self.query(f":{subsystem}:{BKDMMCommands.RANGE}?"))

    def set_autorange(self, subsystem: BKDMMFunction, enable: bool):
        """Set Auto range for the provided subsystem function.

        Args:
            subsystem(BKDMMFunction): Subsystem function
            enable(bool): True means Enable Auto range, False means Disable Auto range.

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        enable_val = BKDMMBool.ON if enable else BKDMMBool.OFF

        self.write(f":{subsystem}:{BKDMMCommands.AUTORANGE} {enable_val}")

    def get_autorange(self, subsystem: BKDMMFunction) -> bool:
        """Get Auto range for the provided subsystem function.

        Args:
            subsystem(BKDMMFunction): Subsystem function

        Returns:
            bool: True means Enable Auto range, False means Disable Auto range.

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        return self.query(f":{subsystem}:{BKDMMCommands.AUTORANGE}?") in [BKDMMBool.ON.value, BKDMMBool.ONE.value]

    def set_reference(self, subsystem: BKDMMFunction, reference: float):
        """Set the reference value for provided subsystem function.

        Args:
            subsystem(BKDMMFunction): Subsystem functions
            reference(float): Reference value

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function or reference value specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        if subsystem is BKDMMFunction.VOLTAGE_AC and not -757.5 <= reference < 757.5:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {reference} expected between -757.5 to 757.5.")

        if subsystem is BKDMMFunction.VOLTAGE_DC and not -1010 <= reference < 1010:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {reference} expected between -1010 to 1010.")

        if subsystem is BKDMMFunction.CURRENT_AC and not 0 <= reference < 20:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {reference} expected between -20 to 20.")

        if subsystem is BKDMMFunction.CURRENT_DC and not -20 <= reference < 20:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {reference} expected between 0 to 20.")

        if subsystem is BKDMMFunction.RESISTANCE and not 0 <= reference < 20e6:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {reference} expected between 0 to 20e6.")

        if subsystem is BKDMMFunction.FREQUENCY and not 0 <= reference < 1e6:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {reference} expected between 0 to 1e6.")

        if subsystem is BKDMMFunction.PERIOD and not 0 <= reference < 1:
            raise BKDMMCommandExecutionError(f"Unacceptable range Value {reference} expected between 0 to 1.")

        self.write(f":{subsystem}:{BKDMMCommands.REFERENCE} {reference}")

    def get_reference(self, subsystem: BKDMMFunction) -> float:
        """Get the reference value for voltage AC and DC subsystem.

        Args:
            subsystem(BKDMMFunction): Subsystem functions

        Returns:
            float: reference value.

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        return float(self.query(f":{subsystem}:{BKDMMCommands.REFERENCE}?"))

    def set_reference_state(self, subsystem: BKDMMFunction, enable: bool):
        """Set reference state for the provided subsystem function.

        Args:
            subsystem(BKDMMFunction): Subsystem function
            enable(bool): True means Enable reference, False means Disable reference.

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        enable_val = BKDMMBool.ON if enable else BKDMMBool.OFF

        self.write(f":{subsystem}:{BKDMMCommands.REFERENCE}:{BKDMMCommands.STATE} {enable_val}")

    def get_reference_state(self, subsystem: BKDMMFunction) -> bool:
        """Get referenced state for the provided subsystem function.

        Args:
            subsystem(BKDMMFunction): Subsystem function

        Returns:
            bool: True means reference is enabled, False means reference is disabled.

        Raises:
            BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        return self.query(f":{subsystem}:{BKDMMCommands.REFERENCE}:" f"{BKDMMCommands.STATE}?") in [
            BKDMMBool.ON.value,
            BKDMMBool.ONE.value,
        ]

    def acquire_reference(self, subsystem: BKDMMFunction):
        """Acquire input signal as reference.

        Args:
           subsystem(BKDMMFunction): Subsystem functions

        Raises:
           BKDMMCommandExecutionError: Invalid subsystem function specified.
        """
        if not isinstance(subsystem, BKDMMFunction):
            raise BKDMMCommandExecutionError(f"{subsystem} is an invalid data type, subsystem requires BKDMMFunction.")

        self.write(f":{subsystem}:{BKDMMCommands.REFERENCE}:{BKDMMCommands.ACQUIRE}")

    def fetch_measurement(self) -> str:
        """Fetch last available measurement."""
        return self.query(f":{BKDMMCommands.FETCH}?")
