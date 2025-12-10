from kgstand.test_equipments.core.visa import VisaPlug

class GW_AEL5006(VisaPlug):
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
        """Initialise GW AEL5006 AC Loader."""
        if resource_manager != "@mock":
            visa_resource_name = f"ASRL{visa_resource_name}::INSTR"
        self.visa_resource_name = visa_resource_name
        super().__init__(
            visa_resource_name=visa_resource_name,
            write_termination=write_termination,
            read_termination=read_termination,
            timeout=timeout,
            resource_manager=resource_manager,
            baud_rate=115200,
            *args,
            **kwargs,
        )

    def idn(self) -> str:
        """Return instrument identification string (if supported)."""
        return self.query("*IDN?").strip()

    def set_remote_mode(self) -> None:
        """Enter remote mode."""
        self.write("REMOTE")


    def clear(self) -> None:
        """Clear status and error queue."""
        self.write("CLR")

    # ----------- Mode & Setpoints -----------
    # 0|1|2|3|4 : CC|LIN|CR|CV|CP  (confirm with your manual)
    _MODE_MAP = {"CC": 0, "LIN": 1, "CR": 2, "CV": 3, "CP": 4}

    def set_cc_mode(self, mode) -> None:
        """
        Accepts either an int (0..4) or a string in {"CC","LIN","CR","CV","CP"}.
        """
        if isinstance(mode, str):
            mode_up = mode.strip().upper()
            if mode_up not in self._MODE_MAP:
                raise ValueError("mode string must be one of: CC, LIN, CR, CV, CP")
            mode = self._MODE_MAP[mode_up]

        if not isinstance(mode, int) or not (0 <= mode <= 4):
            raise ValueError("mode must be int in range 0..4 or a valid mode string")

        self.write(f"MODE {mode}")

    def set_cc_a(self, current: float) -> None:
        """Set CC mode A current (A)."""
        if current < 0:
            raise ValueError("current must be >= 0")
        self.write(f"CC:A {current:.3f}")

    def set_cc_b(self, current: float) -> None:
        """Set CC mode B current (A)."""
        if current < 0:
            raise ValueError("current must be >= 0")
        self.write(f"CC:B {current:.3f}")

    def set_level(self, lev: int) -> None:
        """Set CC mode Level"""
        self.write(f"LEVEL {lev}")

    # ----------- Load ON/OFF & State -----------
    def set_loader_on(self) -> None:
        self.write("LOAD ON")

    def set_loader_off(self) -> None:
        self.write("LOAD OFF")

    def get_loader_state(self) -> int:
        """
        Returns 0 (OFF) or 1 (ON).
        """
        return int(self.query("LOAD?").strip())

    # ----------- Measurements (recommended for loads) -----------
    def measure_voltage(self) -> float:
        """Measure input voltage (Vrms if AC)."""
        return float(self.query("MEAS:VOLT?").strip())

    def measure_current(self) -> float:
        """Measure input current (Arms if AC)."""
        return float(self.query("MEAS:CURR?").strip())

    def measure_power(self) -> float:
        """Measure input power (W)."""
        return float(self.query("MEAS:POW?").strip())