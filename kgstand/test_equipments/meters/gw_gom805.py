from kgstand.test_equipments.core.visa import VisaPlug

class GW_GOM805(VisaPlug):
    SUPPORTED_MODES = {"OHM", "COMP", "BIN", "TC", "TCONV", "SCAN", "DIODE"}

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
        """Initialise GW GOM805 DC MilliOhm meter."""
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
        try:
            # 設定timeout為5秒
            self.timeout = 5000  # 單位是毫秒
            return self.query("*IDN?").strip()
        except pyvisa.VisaIOError as e:
            raise Exception(f"instrument error: {e}")

    def set_local_mode(self) -> None:
        """Enter Local mode."""
        self.write("SYSTem:LOCal")

    def clear(self) -> None:
        """Clear status and error queue."""
        self.write("*CLS")

    # ----------- Mode & Setpoints -----------
    def set_mode(self, mode: str) -> None:
        """
        Set instrument mode.
        
        Args:
            mode: Mode to set. Must be one of: OHM, COMP, BIN, TC, TCONV, SCAN, DIODE
            
        Raises:
            ValueError: If mode is not supported
            TypeError: If mode is not a string
        """
        # 型別檢查
        if not isinstance(mode, str):
            raise TypeError(f"Mode must be a string, got {type(mode).__name__}")
        
        # 轉換為大寫以便比較
        mode_upper = mode.upper().strip()
        
        # 驗證模式是否支援
        if mode_upper not in self.SUPPORTED_MODES:
            supported_modes_str = ", ".join(sorted(self.SUPPORTED_MODES))
            raise ValueError(
                f"Unsupported mode '{mode}'. "
                f"Supported modes are: {supported_modes_str}"
            )
        
        # 發送命令到儀器
        self.write(f"SENSe:FUNCtion {mode_upper}")

    def get_current_mode(self) -> str:
        """
        Get current instrument mode.
        
        Returns:
            Current mode as string
        """
        return self.query("SENSe:FUNCtion?").strip()

    def set_ohm_mode(self) -> None:
        """
        Validates against a set and sends the normalized token.
        """
        # Send the validated, normalized mode string
        self.write("SENSe:FUNCtion OHM")

    def set_range(self, range_value: float) -> None:
        """Set Range."""
        if range_value < 0:
            raise ValueError("range must be >= 0")
        self.write(f"SENS:RANG {range_value:.3f}")

    # ----------- Measurements (recommended for loads) -----------
    def measure_ohm(self) -> float:
        """Measure input milli ohm."""
        return float(self.query("READ?").strip())