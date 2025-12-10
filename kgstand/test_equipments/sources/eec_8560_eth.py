from kgstand.test_equipments.core.visa import VisaPlug

class eec_8560_eth(VisaPlug):
    """Driver for the EEC 8560 AC source (Ethernet).
    Minimal set: set voltage, set frequency, output on/off.
    """

    def __init__(
        self,
        resource_name: str,
        write_termination: str = "\n",
        read_termination: str = "\n",
        timeout: int = 5000,
        *args,
        **kwargs,
    ):
        super().__init__(
            visa_resource_name=resource_name,
            write_termination=write_termination,
            read_termination=read_termination,
            timeout=timeout,
            *args,
            **kwargs,
        )

    # --- Utility ---
    def identify(self) -> str:
        """Return instrument identification string."""
        return self.query("*IDN?").strip()

    def clear(self) -> None:
        """Clear status subsystem and error queue."""
        self.write("*CLS")   

    def query_opc(self) -> None:
        """Block until all prior commands complete (optional)."""
        _ = self.query("*OPC?").strip()

    # --- Core settings ---
    def set_voltage_ac(self, voltage: float) -> None:
        """
        Set AC RMS voltage. Adds basic sanity checks.
        Many AC sources use OUTP:VOLT for voltage setting.
        """
        if voltage < 0:
            raise ValueError("Voltage must be >= 0")

        self.write(f"OUTP:VOLT:AC {voltage:.1f}")

    def set_frequency(self, frequency: float) -> None:
        """
        Set AC frequency in Hz.
        Many AC sources use OUTP:FREQ for frequency setting.
        """
        if frequency <= 0:
            raise ValueError("Frequency must be > 0")
        self.write(f"OUTP:FREQ {frequency:.1f}")

    def set_current_limit(self, current: float) -> None:
        """
        Set AC current limit.
        Many AC sources use OUTP:CURR:LIM:HIGH for current limit setting.
        """
        if current <= 0:
            raise ValueError("current must be > 0")
        self.write(f"OUTP:CURR:LIM:HIGH {current:.1f}")

    def set_output_off(self) -> None:
        """Turn output OFF."""
        self.write(f"OUTP:STAT OFF")

    def set_output_on(self) -> None:
        """Turn output ON."""
        self.write(f"OUTP:STAT ON")