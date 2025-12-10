"""Factorystand interface for the Chroma 61600 series."""

import time
from enum import Enum

from kgstand.base_exception import FactoryStandBaseException
from kgstand.test_equipments.core.visa import VisaPlug


class ChromaACSourceException(FactoryStandBaseException):
    """Invalid parameters for the Chroma AC Source."""


class ChromaACSourceMeasurements(Enum):
    """Measurement constants."""

    FETCH = "FETCh"
    MEASURE = "MEASure"


class ChromaACSourceVoltageRange(Enum):
    """Voltage range constants."""

    LOW = "LOW"
    HIGH = "HIGH"
    AUTO = "AUTO"


class ChromaACRemoteInhibitState(Enum):
    """Remote inhibit constants."""

    OFF = "OFF"
    LIVE = "LIVE"
    TRIG = "TRIG"


class Chroma61600(VisaPlug):
    """Class to support Chroma 61600 devices."""

    def __init__(self, visa_resource_name: str, timeout: int = 5, resource_manager: str = "@py"):
        """Create a power supply object.

        Args:
            visa_resource_name (str): visa resource identifier string
                this can either be a USB resource string such as `USB0::2665::2171::000000004412::0::INSTR`
                or a serial resource string such as `/dev/chroma`
            timeout (int): timeout in seconds to wait for a reply from the instrument
            resource_manager (string): resource manager to use
        """
        # if a serial resource string has been passed process the resource name
        # if "/dev/" in visa_resource_name:
        visa_resource_name = f"ASRL{visa_resource_name}::INSTR"

        super().__init__(visa_resource_name, timeout=timeout, resource_manager=resource_manager,
                         baud_rate=19200)

    def _get_parameter(self, command: str, trigger: bool = True) -> str:
        """Private method to read a parameter from the instrument.

        Trigger is used to switch between Measure and Fetch commands

        Args:
            command (str): The SCPI name of the parameter to get
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (str): reply from the instrument
        """
        if trigger is True:
            measurement_type = ChromaACSourceMeasurements.MEASURE.value
        else:
            measurement_type = ChromaACSourceMeasurements.FETCH.value

        return self.query(f"{measurement_type}:{command}")

    def set_frequency(self, frequency: float) -> None:
        """Set the output frequency of all three phases.

        Args:
            frequency (float): frequency to set all phases to in Hz
        """
        self.write(f"FREQuency:IMMediate {frequency:.2f}")

    def set_current_limit(self, limit: float) -> None:
        """Set RMS current limit of the AC source.

        Args:
            limit (float): current limit in Amps for the selected phase
        """
        self.write(f"CURRent:LIMit {limit:.2f}")

    def get_current_limit(self) -> float:
        """Return the RMS current limit of the AC source."""
        return float(self.query("CURRent:LIMit?").strip("\r\n"))

    def set_voltage_ac(self, voltage: float) -> None:
        """Set RMS voltage for one channel.

        Valid range low: 0.0 ~ 150.0
        Valid range high: 0.0 ~ 300.0

        Args:
            voltage: Set RMS voltage in Volts for the selected phase
        """
        self.write(f"VOLTage:LEVel:IMMediate:AMPLitude:AC {voltage:.2f}")

    def get_voltage_level_ac(self) -> float:
        """Returns AC voltage level."""
        return float(self.query("VOLTage:LEVel:AC?").strip("\r\n"))

    def set_voltage_dc(self, voltage: float) -> None:
        """Set DC offset for one channel.

        Args:
            voltage: DC offset voltage in Volts for the selected phase
        """
        self.write(f"VOLTage:LEVel:IMMediate:AMPLitude:DC {voltage:.2f}")

    def get_voltage_level_dc(self) -> float:
        """Returns the DC voltage level."""
        return float(self.query("VOLTage:LEVel:DC?").strip("\r\n"))

    def set_voltage_range(self, voltage_range: ChromaACSourceVoltageRange) -> None:
        """Set the output voltage range.

        Args:
            voltage_range: LOW (150 V), HIGH (300 V), AUTO
        """
        self.write(f"VOLTage:RANGe {voltage_range.value}")

    def get_voltage_range(self) -> ChromaACSourceVoltageRange:
        """Returns the output voltage range."""
        return ChromaACSourceVoltageRange(self.query("VOLTage:RANGe?").strip("\r\n"))

    def set_voltage_limit_ac(self, limit: float) -> None:
        """Set the ac voltage limit.

        TODO: check this against the voltage range set

        Args:
            limit: valid range 0.0 ~ 300.0

        Raises:
            ChromaACSourceException: if limit value is out of range.
        """
        if not 0.0 <= limit <= 300.0:
            raise ChromaACSourceException(f"Invalid voltage limit: {limit}. Limit must be in range 0.0 ~ 300.0")

        self.write(f"VOLTage:LIMit:AC {limit:.2f}")

    def get_voltage_limit_ac(self) -> float:
        """Returns the ac output voltage limit.

        TODO: confirm format of voltage limit return val and switch to returning a float.
        """
        return float(self.query("VOLTage:LIMit:AC?").strip("\r\n"))

    def set_output_state(self, state: bool) -> None:
        """Turn on and off the output state of all three channels.

        Args:
            state (bool): True turns on the output, False turns it off
        """
        self.write(f"OUTPut:STATe {'ON' if state else 'OFF'}")

    def get_output_state(self) -> bool:
        """Get the current output state.

        Returns:
            (bool): Current output state, True on, False off

        """
        return self.query("OUTPut?") == "ON"

    def get_current_ac(self, trigger: bool = True) -> float:
        """Get the RMS AC current output from the instrument.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): The RMS AC current output in Amps
        """
        return float(self._get_parameter("CURRent:AC?", trigger))

    def get_current_dc(self, trigger: bool = True) -> float:
        """Get the DC current read from the instrument.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): The DC current output in Amps

        """
        return float(self._get_parameter("CURRent:DC?", trigger))

    def get_current_maximum(self, trigger: bool = True) -> float:
        """Get the absolute value of peak current read from the instrument.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): Absolute value of peak current in Amps

        """
        return float(self._get_parameter("CURRent:AMPLitude:MAXimum?", trigger))

    def get_current_crest(self, trigger: bool = True) -> float:
        """Get the output current crest factor. It is the ratio of peak output current to rms output current.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): Ratio of peak output current to rms output current.
        """
        return float(self._get_parameter("CURRent:CREStfactor?", trigger))

    def get_current_inrush(self, trigger: bool = True) -> float:
        """Get the the inrush current which is being output at the output terminal.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): Inrush current which is being output at the output terminal in Amps
        """
        return float(self._get_parameter("CURRent:INRush?", trigger))

    def get_frequency(self, trigger: bool = True) -> float:
        """Get the the output frequency in Hz.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): The otuput frequency in Hz
        """
        return float(self._get_parameter("FREQuency?", trigger))

    def get_voltage_rms(self, trigger: bool = True) -> float:
        """Get the the output RMS voltage in Volts.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): Output RMS voltage in Volts
        """
        return float(self._get_parameter("VOLTage:ACDC?", trigger))

    def get_voltage_dc(self, trigger: bool = True) -> float:
        """Get the DC composition of output voltage.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): Output DC voltage component in Volts
        """
        return float(self._get_parameter("VOLTage:DC?", trigger))

    def get_power_real(self, trigger: bool = True) -> float:
        """Get the true power which is being output at output terminals in watts.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): True power in watts
        """
        return float(self._get_parameter("POWer:AC?", trigger))

    def get_power_apparent(self, trigger: bool = True) -> float:
        """Get the return the apparent power which is being output at output terminals in volt-amperes.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): Apparent power in volt-amps
        """
        return float(self._get_parameter("POWer:AC:APParent?", trigger))

    def get_power_reactive(self, trigger: bool = True) -> float:
        """Get the the reactive power which is being output at output terminals in volt-amperes.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): Reactive power in volt-amps
        """
        return float(self._get_parameter("POWer:AC:REACtive?", trigger))

    def get_power_factor(self, trigger: bool = True) -> float:
        """Get the the power factor which is being output at output terminals.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): power factor ratio
        """
        return float(self._get_parameter("POWer:AC:PFACtor?", trigger))

    def get_power_total(self, trigger: bool = True) -> float:
        """Get the return the total true power which is being output at 3-phase of output terminals in watts.

        Args:
            trigger (bool): True triggers the device to get new data, False gets the value in the buffer

        Returns:
            (float): total power in watts
        """
        # -1 imples that it applies to all phases
        return float(self._get_parameter("POWer:AC:TOTal?", trigger))

    def set_configure_inhibit(self, state: ChromaACRemoteInhibitState) -> None:
        """Set the remote inhibit state.

        Args:
            state: OFF, LIVE or TRIG
        """
        self.write(f"CONFigure:INHibit {state.value}")

    def get_configure_inhibit(self) -> str:
        """Return the remote inhibit state.

        TODO: switch to return ChromaACRemoteInhibitState.
        """
        return ChromaACRemoteInhibitState(self.query("CONFigure:INHibit?").strip("\r\n"))

    def clear_output_protection(self) -> None:
        """Clear the latch that disables the output when an error state is detected.

        Error states are overcurrent (OC), overtemperature (OT), overpower (OP) or remote inhibit(RI).

        All conditions which generated the fault must be removed before the latch is cleared.
        """
        self.write("OUTPut:PROTection:CLEar")
