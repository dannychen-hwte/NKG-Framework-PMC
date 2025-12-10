from kgstand.test_equipments.core.visa import VisaPlug

class fluke_8845a_eth(VisaPlug):
    """Driver for the Fluke 8845A Multimeter (Ethernet)."""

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

    def set_remote_mode(self) -> None:
        self.write("SYST:REM")

    def set_local_mode(self) -> None:
        self.write("SYST:LOC")

    def idn(self) -> str:
        return self.query("*IDN?").strip()

    def read_dcv(self) -> float:
        return float(self.query("MEAS:VOLT:DC? 10").strip())

