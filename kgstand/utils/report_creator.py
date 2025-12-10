import csv
import json
from datetime import datetime
from typing import List, Dict, Optional
import os

class UUTTestReport:
    """
    UUT (Unit Under Test) test report generator
    
    Features:
    - Set UUT MAC and SN as header information
    - Add test result records
    - Generate CSV format test reports
    - Support specifying report file location
    - File names automatically include PASS/FAIL based on test results
    """
    
    def __init__(self, mac: str, serial_number: str, report_dir: str = "."):
        """
        Initialize test report
        
        Args:
            mac (str): UUT MAC address
            serial_number (str): UUT serial number  
            report_dir (str): Report file directory, default is current directory
        """
        self.mac = mac
        self.serial_number = serial_number
        self.report_dir = report_dir
        self.test_data: List[Dict] = []
        
        # Create report directory if it doesn't exist
        if not os.path.exists(self.report_dir):
            os.makedirs(self.report_dir)
            print(f"Created report directory: {self.report_dir}")
        
    def add_test_result(self, test_item: str, test_message: str, result: str):
        """
        Add test result
        
        Args:
            test_item (str): Test item name
            test_message (str): Test message/description
            result (str): Test result (e.g., PASS, FAIL, SKIP)
        """
        test_record = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "test_item": test_item,
            "test_message": test_message,
            "result": result
        }
        self.test_data.append(test_record)
        print(f"Added test record: {test_item} - {result}")
    
    def _get_overall_result(self) -> str:
        """
        Get overall test result
        
        Returns:
            str: "FAIL" if any test failed, otherwise "PASS"
        """
        if not self.test_data:
            return "UNKNOWN"
            
        for record in self.test_data:
            if record["result"].upper() == "FAIL":
                return "FAIL"
        
        return "PASS"
    
    def generate_csv_report(self, filename: Optional[str] = None) -> str:
        """
        Generate CSV format test report
        
        Args:
            filename (str, optional): Output filename, default uses SN_PASS/FAIL_timestamp.csv
            
        Returns:
            str: Generated file full path
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            overall_result = self._get_overall_result()
            filename = f"{self.serial_number}_{overall_result}_{timestamp}.csv"
        
        # Ensure filename ends with .csv
        if not filename.endswith('.csv'):
            filename += '.csv'
        
        # Combine full file path
        full_path = os.path.join(self.report_dir, filename)
        
        try:
            with open(full_path, 'w', newline='', encoding='utf-8') as csvfile:
                # Write header information
                csvfile.write(f"MAC,{self.mac}\n")
                csvfile.write(f"SN,{self.serial_number}\n")
                csvfile.write("\n")  # Empty line separator
                
                # Write test data field titles
                fieldnames = ['timestamp', 'test_item', 'test_message', 'result']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                # Write test data
                for test_record in self.test_data:
                    writer.writerow(test_record)
            
            overall_result = self._get_overall_result()
            print(f"CSV report generated: {full_path}")
            print(f"Total test records: {len(self.test_data)}")
            print(f"Overall result: {overall_result}")
            return full_path
            
        except Exception as e:
            print(f"Error generating CSV report: {e}")
            raise
    
    def get_test_summary(self) -> Dict:
        """
        Get test summary statistics
        
        Returns:
            dict: Dictionary containing test statistics
        """
        if not self.test_data:
            return {"total": 0, "pass": 0, "fail": 0, "skip": 0, "other": 0}
        
        summary = {"total": len(self.test_data), "pass": 0, "fail": 0, "skip": 0, "other": 0}
        
        for record in self.test_data:
            result = record["result"].upper()
            if result == "PASS":
                summary["pass"] += 1
            elif result == "FAIL":
                summary["fail"] += 1
            elif result == "SKIP":
                summary["skip"] += 1
            else:
                summary["other"] += 1
        
        return summary
    
    def print_summary(self):
        """
        Print test summary
        """
        summary = self.get_test_summary()
        overall_result = self._get_overall_result()
        print(f"\nTest Summary - MAC: {self.mac}, SN: {self.serial_number}")
        print(f"Total tests: {summary['total']}")
        print(f"Passed: {summary['pass']}")
        print(f"Failed: {summary['fail']}")
        print(f"Skipped: {summary['skip']}")
        print(f"Other: {summary['other']}")
        print(f"Overall result: {overall_result}")
        
        if summary['total'] > 0:
            pass_rate = (summary['pass'] / summary['total']) * 100
            print(f"Pass rate: {pass_rate:.1f}%")
    
    def set_mac(self, mac:str):
        """
        set mac
        """
        self.mac=mac
        print("Mac set")

    def clear_test_data(self):
        """
        Clear test data
        """
        self.test_data.clear()
        print("Test data cleared")
    
    def save_raw_data(self, filename: Optional[str] = None) -> str:
        """
        Save raw test data as JSON format
        
        Args:
            filename (str, optional): Output filename
            
        Returns:
            str: Generated file full path
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            overall_result = self._get_overall_result()
            filename = f"{self.serial_number}_{overall_result}_{timestamp}_raw.json"
        
        # Combine full file path
        full_path = os.path.join(self.report_dir, filename)
        
        data = {
            "mac": self.mac,
            "serial_number": self.serial_number,
            "overall_result": self._get_overall_result(),
            "test_data": self.test_data,
            "summary": self.get_test_summary()
        }
        
        try:
            with open(full_path, 'w', encoding='utf-8') as jsonfile:
                json.dump(data, jsonfile, indent=2, ensure_ascii=False)
            
            print(f"Raw data saved: {full_path}")
            return full_path
            
        except Exception as e:
            print(f"Error saving raw data: {e}")
            raise

# Usage example
# if __name__ == "__main__":
#     # Create test report instance with specified report directory
#     report = UUTTestReport(
#         mac="AA:BB:CC:DD:EE:FF", 
#         serial_number="SN123456789",
#         report_dir="./test_reports"  # Specify report directory
#     )
    
#     # Add test results
#     report.add_test_result("Power ON Test", "Check if device can boot normally", "PASS")
#     report.add_test_result("MAC Address Test", "MAC: AA:BB:CC:DD:EE:FF", "PASS")
#     report.add_test_result("Network Connection", "Check network connection function", "PASS")
#     report.add_test_result("WiFi Signal Strength", "WiFi signal strength -45dBm", "PASS")
#     report.add_test_result("Ethernet Port", "Wired network connection test", "FAIL")  # One FAIL
#     report.add_test_result("USB Port", "USB port function test", "SKIP")
#     report.add_test_result("Memory Test", "Memory read/write test", "PASS")
    
#     # Print test summary
#     report.print_summary()
    
#     # Generate CSV report (filename will contain FAIL because of test failure)
#     csv_file = report.generate_csv_report()
    
#     # Save raw data
#     json_file = report.save_raw_data()
    
#     print(f"\nGenerated files:")
#     print(f"  - CSV report: {csv_file}")
#     print(f"  - Raw data: {json_file}")
    
#     print(f"\nNote: Filename contains 'FAIL' because some test items failed")
    
#     # Demonstrate all PASS scenario
#     print(f"\n" + "="*50)
#     print("Demonstrating all tests pass scenario:")
    
#     report_pass = UUTTestReport(
#         mac="11:22:33:44:55:66", 
#         serial_number="SN987654321",
#         report_dir="./test_reports"
#     )
    
#     report_pass.add_test_result("Power ON Test", "Check if device can boot normally", "PASS")
#     report_pass.add_test_result("MAC Address Test", "MAC: 11:22:33:44:55:66", "PASS")
#     report_pass.add_test_result("Network Connection", "Check network connection function", "PASS")
    
#     csv_file_pass = report_pass.generate_csv_report()
#     print(f"Note: Filename contains 'PASS' because all tests passed")