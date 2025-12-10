import pyvisa
import time
from enum import Enum


class MTEPTS4003_DirectVisa:
    """Direct PyVISA implementation of MTE PTS 400.3 control (bypassing VisaPlug)"""
    
    def __init__(
        self,
        com_port: str,
        timeout: int = 5000,
        baud_rate: int = 115200,
        write_termination: str = "\r",
        read_termination: str = "\r"
    ):
        """Initialize using direct PyVISA (same as working test_mte.py)"""
        self.com_port = com_port
        self.timeout = timeout
        self.baud_rate = baud_rate
        self.write_termination = write_termination
        self.read_termination = read_termination
        
        # Initialize connection
        self.rm = None
        self.instrument = None
        self._connect()
    
    def _connect(self):
        """Connect to instrument using direct PyVISA"""
        try:
            self.rm = pyvisa.ResourceManager()
            self.instrument = self.rm.open_resource(f'ASRL{self.com_port}::INSTR')
            
            # Set communication parameters (exactly like working test_mte.py)
            self.instrument.baud_rate = self.baud_rate
            self.instrument.data_bits = 8
            self.instrument.parity = pyvisa.constants.Parity.none
            self.instrument.stop_bits = pyvisa.constants.StopBits.one
            self.instrument.timeout = self.timeout
            self.instrument.write_termination = self.write_termination
            self.instrument.read_termination = self.read_termination
            
            # Initialize device mode (like working example)
            self.instrument.write('MODE0')
            time.sleep(2)
            
            print(f"Connected to ASRL{self.com_port}::INSTR successfully")
            
        except Exception as e:
            print(f"Connection failed: {e}")
            raise
    
    def write(self, command: str):
        """Write command to instrument"""
        if self.instrument:
            self.instrument.write(command)
        else:
            raise Exception("Not connected to instrument")
    
    def read(self) -> str:
        """Read response from instrument with proper encoding handling"""
        if self.instrument:
            try:
                return self.instrument.read()
            except UnicodeDecodeError:
                # If ASCII decoding fails, try reading as bytes and decode with error handling
                try:
                    # Read raw bytes
                    raw_data = self.instrument.read_bytes(1024)
                    # Try different encodings
                    for encoding in ['utf-8', 'latin-1', 'cp1252']:
                        try:
                            return raw_data.decode(encoding).strip()
                        except UnicodeDecodeError:
                            continue
                    # If all fail, decode with error replacement
                    return raw_data.decode('ascii', errors='replace').strip()
                except:
                    # Fallback: return empty string
                    return ""
        else:
            raise Exception("Not connected to instrument")
    
    def close(self):
        """Close connection"""
        try:
            if self.instrument:
                self.instrument.close()
            if self.rm:
                self.rm.close()
        except:
            pass
    
    # Source Control Functions
    
    def set_source_voltage(self, id: int, voltage: float) -> None:
        """Set voltage (V)"""
        self.write(f"S.U{id},{voltage}")
    
    def set_source_current(self, id: int, current: float) -> None:
        """Set current (A)"""
        self.write(f"S.I{id},{current}")
    
    def set_source_angle(self, id: int, angle: float) -> None:
        """Set angle (degrees)"""
        self.write(f"S.W{id},{angle}")
    
    def set_source_phase(self, id: int, phase: float) -> None:
        """Set phase (degrees)"""
        self.write(f"S.PH{id},{phase}")
    
    def set_source_frequency(self, frequency: float) -> None:
        """Set frequency (Hz)"""
        self.write(f"S.FRQ{frequency}")
    
    def set_source_output_off(self) -> None:
        """Turn off source output"""
        self.write("S.OFF")
    
    def set_source_output_on(self) -> None:
        """Turn on source output"""
        self.write("S.SET")
    
    # Meter configurate Functions
    def set_meter_ref_power(self) -> None:
        """Set reference P for input 1"""
        self.write(f"FF1") 

    def set_meter_measurment_current_db0(self) -> None:
        """Standard current input (120A) (default setting) """
        self.write(f"DB0")   

    def set_meter_measurment_current_db1(self) -> None:
        """Select 12A current inputs """
        self.write(f"DB1")   

    def set_meter_measurment_off(self) -> None:
        """關閉量測電錶"""
        self.write(f"FF0")   

    def set_meter_measurment_on(self) -> None:
        """開啟量測電錶"""
        self.write(f"FF")   

    def set_meter_cycle(self, cycle: int) -> None:
        """Set cycle """
        self.write(f"TN{cycle}")    

    def set_meter_cr(self, cr: int) -> None:
        """Set C/R"""
        self.write(f"cp{cr}")

    def set_meter_tn(self, tn: int) -> None:
        """Set T/N"""
        self.write(f"TU{tn}")    

    # Meter Reading Functions
    
    def read_meter_current(self) -> dict:
        """Read meter current values"""
        self.write("?1")
        response = self.read().strip()
        return self._parse_meter_response(response, ["I1", "I2", "I3"])
    
    def read_meter_voltage(self) -> dict:
        """Read meter voltage values"""
        self.write("?2")
        response = self.read().strip()
        return self._parse_meter_response(response, ["U1", "U2", "U3"])
    
    def read_meter_power(self) -> dict:
        """Read meter power values"""
        self.write("?3")
        response = self.read().strip()
        return self._parse_meter_response(response, ["P1", "P2", "P3"])
    
    def read_meter_angle(self) -> dict:
        """Read meter phase angle current to voltage """
        self.write("?9")
        response = self.read().strip()
        return self._parse_meter_response(response, ["W1", "W2", "W3"])

    def read_meter_signal_frequency(self) -> dict:
        """Read meter signal frequency values
        Returns: dict with format {"item_id": str, "frequency": float}
        Response format: "項次號,頻率值"
        Example: "EL,59.99989"
        """
        self.write("?13")
        response = self.read().strip()
        return self._parse_frequency_response(response)
    
    def _parse_frequency_response(self, response: str) -> dict:
        """Parse frequency response format: EL,59.99989"""
        try:
            parts = response.split(',')
            if len(parts) >= 2:
                return {
                    "item_id": parts[0],
                    "frequency": float(parts[1])
                }
            else:
                return {"error": "Invalid format", "raw_response": response}
        except Exception as e:
            return {"error": str(e), "raw_response": response}
        
    def read_meter_error_rate(self) -> dict:
        """Read meter error rate with encoding error handling"""
        try:
            self.write("?10")
            response = self.read().strip()
            return self._parse_error_response(response)
        except Exception as e:
            # If reading fails due to encoding issues, try alternative approach
            try:
                # Read raw bytes and handle encoding
                raw_data = self.instrument.read_bytes(1024)
                # Try to decode with different encodings
                for encoding in ['utf-8', 'latin-1', 'cp1252', 'ascii']:
                    try:
                        response = raw_data.decode(encoding).strip()
                        return self._parse_error_response(response)
                    except UnicodeDecodeError:
                        continue
                
                # If all encodings fail, return error
                return {"error": f"Encoding error: {str(e)}", "raw_bytes": raw_data.hex()}
                
            except Exception as e2:
                return {"error": f"Read error: {str(e2)}"}
    
    def _parse_meter_response(self, response: str, value_names: list) -> dict:
        """Parse meter response with comma-separated values"""
        try:
            parts = response.split(',')
            if len(parts) >= 4:
                result = {"item_id": parts[0]}
                for i, name in enumerate(value_names):
                    value_str = parts[i + 1]
                    if value_str == "--------":
                        result[name] = None
                    else:
                        try:
                            result[name] = float(value_str)
                        except ValueError:
                            result[name] = None
                return result
            else:
                return {"error": "Invalid format", "raw_response": response}
        except Exception as e:
            return {"error": str(e), "raw_response": response}
    
    def _parse_error_response(self, response: str) -> dict:
        """Parse error rate response with updated format: EI,-0.43880"""
        try:
            # Handle both old format (with spaces) and new format (comma-separated)
            if ',' in response:
                # New format: "EI,-0.43880"
                parts = response.split(',')
                if len(parts) >= 2:
                    return {
                        "item_id": parts[0],
                        "error_rate": float(parts[1])
                    }
            return {"error": "Invalid format", "raw_response": response}
            
        except Exception as e:
            return {"error": str(e), "raw_response": response}
    
    # Convenience Methods
    
    def configure_source_single_phase(self, voltage: float, current: float, frequency: float = 60.0):
        """Configure single-phase source"""
        print(f"Configuring single-phase source: {voltage}V, {current}A, {frequency}Hz")
        
        # Follow exact sequence from working test_mte.py
        self.set_source_voltage(1, 0)
        self.set_source_voltage(2, 0)
        self.set_source_voltage(3, voltage)
        self.set_source_current(1, 0)
        self.set_source_current(2, 0)
        self.set_source_current(3, current)
        self.set_source_angle(1, 0)
        self.set_source_angle(2, 0)
        self.set_source_angle(3, 0)
        self.set_source_phase(1, 0)
        self.set_source_phase(2, 0)
        self.set_source_phase(3, 0)
        self.set_source_frequency(frequency)
        self.set_source_frequency(frequency)
        self.set_source_output_off()

    def configure_source_single_phase_angle(self, voltage: float, current: float, frequency: float = 60.0, angle: float = 60.0):
        """Configure single-phase source"""
        print(f"Configuring single-phase source: {voltage}V, {current}A, {frequency}Hz")
        
        # Follow exact sequence from working test_mte.py
        self.set_source_voltage(1, 0)
        self.set_source_voltage(2, 0)
        self.set_source_voltage(3, voltage)
        self.set_source_current(1, 0)
        self.set_source_current(2, 0)
        self.set_source_current(3, current)
        self.set_source_angle(1, 0)
        self.set_source_angle(2, 0)
        self.set_source_angle(3, angle)
        self.set_source_phase(1, 0)
        self.set_source_phase(2, 0)
        self.set_source_phase(3, 0)
        self.set_source_frequency(frequency)
        self.set_source_frequency(frequency)
        self.set_source_output_off()        

    def configure_meter(self, cycle : int = 1, cr: int = 3200, tn: int = 10):
        """Configure meter"""
        print(f"Configuring meter: {cycle}cycle, {cr}C/R, {tn}T/N")
        self.set_meter_cycle(cycle)
        self.set_meter_cr(cr)
        self.set_meter_tn(tn)
        self.set_meter_ref_power()
        self.set_meter_measurment_off()
        time.sleep(2)
        self.set_meter_measurment_on()

    
    def read_all_values(self) -> dict:
        """Read all meter values with error handling"""
        try:
            current_data = self.read_meter_current()
            voltage_data = self.read_meter_voltage()
            power_data = self.read_meter_power()
            angle_data = self.read_meter_angle()
            frequency_data = self.read_meter_signal_frequency()

            # Try to read error rate, but handle encoding issues gracefully
            try:
                error_data = self.read_meter_error_rate()
            except Exception as e:
                error_data = {"error": f"Error rate read failed: {str(e)}"}
            
            return {
                "current": current_data,
                "voltage": voltage_data,
                "power": power_data,
                "angle": angle_data,
                "frequency": frequency_data,
                "error": error_data,
                "timestamp": time.time()
            }
        except Exception as e:
            return {"error": str(e)}
    
    def monitor_continuously(self, duration: float = 60.0, interval: float = 2.0):
        """Monitor readings continuously"""
        print(f"Starting continuous monitoring for {duration} seconds...")
        
        readings = []
        start_time = time.time()
        
        try:
            while (time.time() - start_time) < duration:
                data = self.read_all_values()
                elapsed = time.time() - start_time
                data["elapsed_time"] = elapsed
                readings.append(data)

                if "error" not in data:
                    print(f"Reading error at {elapsed:.1f}s: {data['error']}")
                else:
                    current = data["current"]
                    voltage = data["voltage"]
                    power = data["power"]
                    error = data["error"]
                    
                    print(f"Time: {elapsed:.1f}s")
                    print(f"  Current: I1={current.get('I1')}, I2={current.get('I2')}, I3={current.get('I3')}")
                    print(f"  Voltage: U1={voltage.get('U1')}, U2={voltage.get('U2')}, U3={voltage.get('U3')}")
                    print(f"  Power: P1={power.get('P1')}, P2={power.get('P2')}, P3={power.get('P3')}")
                    if "error" not in error:
                        print(f"  Error Rate: {error.get('error_rate')}%")
                    print("-" * 50)
                
                
                time.sleep(interval)
                
        except KeyboardInterrupt:
            print("\nMonitoring stopped by user")
        except Exception as e:
            print(f"Monitoring error: {e}")
        
        return readings



# if __name__ == "__main__":
#     test_direct_pyvisa()