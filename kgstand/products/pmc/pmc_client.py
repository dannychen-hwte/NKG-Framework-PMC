import json

import requests
from requests.auth import HTTPBasicAuth

# Assumed Redfish URI Constants
# The actual ManagerId and ChassisId should be determined based on your PMC configuration.
MANAGER_ID = "PMC_0"  # Based on the firmware library path structure example
CHASSIS_ID = "Shelf"  # Based on the ChassisType mentioned in the specification


class PMCRedfishClient:
    """
    PMC RedFish Client class for communication with the Supermicro PWS-PMC02-O3 PMC module.

    Implements key Redfish API methods for management, power monitoring, and firmware
    inventory based on the PWS-PMC02-O3 specification.
    """

    # --- Redfish API URI Definitions ---
    REDFISH_ROOT_URI = "/redfish/v1"
    MANAGER_URI = f"{REDFISH_ROOT_URI}/Managers/{MANAGER_ID}"
    CHASSIS_POWER_SUBSYSTEM_URI = (
        f"{REDFISH_ROOT_URI}/Chassis/{CHASSIS_ID}/PowerSubsystem"
    )
    FIRMWARE_INVENTORY_URI = f"{REDFISH_ROOT_URI}/UpdateService/FirmwareInventory"

    # --- Redfish Action URI Definitions ---
    MANAGER_RESET_ACTION_URI = f"{MANAGER_URI}/Actions/Manager.Reset"
    MANAGER_RESET_TO_DEFAULTS_ACTION_URI = (
        f"{MANAGER_URI}/Actions/Manager.ResetToDefaults"
    )

    # --- Redfish JSON Payload Definitions ---
    # Reboot PMC (Graceful Restart)
    JSON_REBOOT_GRACEFUL = {"ResetType": "GracefulRestart"}

    # Restore to factory defaults (ResetAll)
    JSON_FACTORY_RESET = {"ResetType": "ResetAll"}

    def __init__(
        self, host: str, username: str, password: str, verify_ssl: bool = False
    ):
        """
        Initializes the Redfish client.

        Args:
            host: The IP address or hostname of the PMC.
            username: Redfish login username.
            password: Redfish login password.
            verify_ssl: Whether to verify the SSL/TLS certificate (default is False,
                        as PMCs often use self-signed certificates).
        """
        # Redfish typically uses the HTTPS protocol
        self.base_url = f"https://{host}"
        self.auth = HTTPBasicAuth(username, password)
        self.verify_ssl = verify_ssl

    def _make_request(
        self,
        method: str,
        uri: str,
        json_data: dict = None,
        data=None,
        headers: dict = None,
    ):
        """
        Generic request method for Redfish API calls.

        Args:
            method: HTTP method (e.g., "GET", "POST").
            uri: The relative Redfish URI (e.g., /redfish/v1/Chassis/Shelf).
            json_data: JSON payload to send with the request.
            data: Raw data to send with the request.
            headers: Optional dictionary of HTTP Headers to send with the Request.

        Returns:
            requests.Response object if successful, None otherwise.
        """
        url = self.base_url + uri

        try:
            response = requests.request(
                method,
                url,
                auth=self.auth,
                json=json_data,
                data=data,
                headers=headers,
                verify=self.verify_ssl,
                timeout=15,
            )
            response.raise_for_status()  # Raise an exception for 4xx/5xx status codes
            return response
        except requests.exceptions.RequestException as e:
            print(f"Redfish request failed ({method} {uri}): {e}")
            return None

    # --- API Method Implementations ---

    def get_service_root(self) -> dict | None:
        """
        Retrieves information from the Redfish Service Root (/redfish/v1).

        Returns:
            A dictionary containing the Service Root JSON, or None on failure.
        """
        print("=> Retrieving Service Root information...")
        response = self._make_request("GET", self.REDFISH_ROOT_URI)
        if response:
            return response.json()
        return None

    def reboot_pmc(self, graceful: bool = True) -> requests.Response | None:
        """
        Reboots the PMC (Manager.Reset Action).

        Args:
            graceful: True uses GracefulRestart, False uses ForceRestart.

        Returns:
            requests.Response object or None on failure.
        """
        reset_type = "GracefulRestart" if graceful else "ForceRestart"
        print(f"=> Rebooting PMC (ResetType: {reset_type})...")

        payload = {"ResetType": reset_type}

        # Action URI: /redfish/v1/Managers/<ManagerId>/Actions/Manager.Reset
        response = self._make_request(
            "POST", self.MANAGER_RESET_ACTION_URI, json_data=payload
        )

        if response:
            print(f"PMC reboot request succeeded, status code: {response.status_code}")
        return response

    def factory_reset_pmc(self) -> requests.Response | None:
        """
        Resets the PMC to factory defaults (Manager.ResetToDefaults Action).

        The payload used is `{"ResetType": "ResetAll"}`.

        Returns:
            requests.Response object or None on failure.
        """
        print("=> PMC Factory Reset (ResetType: ResetAll)...")

        # Action URI: /redfish/v1/Managers/<ManagerId>/Actions/Manager.ResetToDefaults
        response = self._make_request(
            "POST",
            self.MANAGER_RESET_TO_DEFAULTS_ACTION_URI,
            json_data=self.JSON_FACTORY_RESET,
        )

        if response:
            print(
                f"PMC factory reset request succeeded, status code: {response.status_code}"
            )
        return response

    def list_firmware_inventory(self) -> dict | None:
        """
        Lists all firmware inventory entries (UpdateService/FirmwareInventory).

        This includes the current firmware versions of the PMC and any components
        it manages (e.g., PSUs) that support firmware inventory tracking.

        Returns:
            A dictionary containing the FirmwareInventory Collection JSON, or None on failure.
        """
        print("=> Retrieving Firmware Inventory list...")
        # URI: /redfish/v1/UpdateService/FirmwareInventory/
        response = self._make_request("GET", self.FIRMWARE_INVENTORY_URI)

        if response:
            return response.json()
        return None

    def list_power_supplies(self) -> dict | None:
        """
        Lists all Power Supplies connected to the PMC (PowerSupplies Collection).

        Returns:
            A dictionary containing the PowerSupplies Collection JSON, or None on failure.
        """
        print("=> Retrieving Power Supplies list...")
        # URI: /redfish/v1/Chassis/<ChassisId>/PowerSubsystem/PowerSupplies/
        power_supplies_uri = f"{self.CHASSIS_POWER_SUBSYSTEM_URI}/PowerSupplies"
        response = self._make_request("GET", power_supplies_uri)

        if response:
            return response.json()
        return None

    def get_power_supply_info(self, psu_id: str) -> dict | None:
        """
        Retrieves detailed information for a specific Power Supply unit.

        Args:
            psu_id: The ID of the Power Supply unit (e.g., 'PSU1').

        Returns:
            A dictionary containing the PowerSupply Resource JSON, or None on failure.
        """
        print(f"=> Retrieving detailed information for Power Supply {psu_id}...")
        # URI: /redfish/v1/Chassis/<ChassisId>/PowerSubsystem/PowerSupplies/<powerunit>
        psu_info_uri = f"{self.CHASSIS_POWER_SUBSYSTEM_URI}/PowerSupplies/{psu_id}"
        response = self._make_request("GET", psu_info_uri)

        if response:
            return response.json()
        return None


# --- JSON Structures / API Examples (Based on Specification) ---

# 1. Manager.Reset (Reboot PMC) Request Body Example
# Source: 10.7.4 PMC reboot
JSON_MANAGER_RESET_EXAMPLE = {"ResetType": "GracefulRestart"}  # or "ForceRestart"

# 2. Manager.ResetToDefaults (Factory Reset) Request Body Example
# Source: 10.7.3 Factory Reset on PMC
JSON_MANAGER_RESET_TO_DEFAULTS_EXAMPLE = {"ResetType": "ResetAll"}

# 3. Firmware Update UpdateService.Update Request Body Example (Parameters)
# Source: 10.7.5 Firmware Operation, Redfish Description Update PMC firmware
# Note: Actual firmware update uses multipart/form-data. This is the JSON parameters part.
JSON_FIRMWARE_UPDATE_PARAMETERS_EXAMPLE = {
    "@Redfish.OperationApplyTime": "Immediate",
    "Targets": [
        "/redfish/v1/UpdateService/FirmwareInventory/PMC_0"  # PMC_0 is the target for PMC FW update
    ],
}

# 4. PowerSupply Resource Info Example (Partial fields)
# Source: 11.31 PowerSupply 1.1.0 Schema, 10.12 Power Units Information
# This is the body of GET /redfish/v1/Chassis/<ChassisId>/PowerSubsystem/PowerSupplies/<powerunit>
JSON_POWER_SUPPLY_INFO_EXAMPLE = {
    "@odata.type": "#PowerSupply.v1_1_0.PowerSupply",
    "Id": "PSU1",
    "Name": "Power Supply 1",
    "FirmwareVersion": "x.y.z",
    "Model": "SuperMicro-PSU-Model",
    "SerialNumber": "XXXXXXXXXXXX",
    "Status": {"State": "Enabled", "Health": "OK"},
    "InputVoltage": {
        "Reading": 220.5,
        "DataSourceUri": "/redfish/v1/Chassis/Shelf/Sensors/ps1_input_voltage",
    },
    "OutputPowerWatts": {
        "Reading": 1200,
        "DataSourceUri": "/redfish/v1/Chassis/Shelf/Sensors/ps1_output_power",
    },
    # More properties, e.g., TemperatureCelsius, LineInputStatus, OEM extensions...
}

# --- Usage Example (Uncomment to test, replace with actual IP and credentials) ---

"""
if __name__ == '__main__':
    # Replace these with your actual PMC IP, username, and password
    PMC_HOST = "192.168.100.100"
    PMC_USER = "root"
    PMC_PASS = "password"

    client = PMCRedfishClient(PMC_HOST, PMC_USER, PMC_PASS)

    # 1. Get Service Root information
    service_root = client.get_service_root()
    print("\n--- Service Root ---")
    if service_root:
        print(json.dumps(service_root, indent=2))

    # 2. List Firmware Inventory
    firmware_inventory = client.list_firmware_inventory()
     print("\n--- Firmware Inventory ---")
    if firmware_inventory:
        print(json.dumps(firmware_inventory, indent=2))

    # 3. List Power Supplies
    power_supplies = client.list_power_supplies()
    print("\n--- Power Supplies List ---")
    if power_supplies:
        print(json.dumps(power_supplies, indent=2))

    # 4. Get detailed info for a PSU (assuming PSU1 exists)
    # psu_info = client.get_power_supply_info('PSU1')
    # print(f"\n--- Power Supply PSU1 Info ---")
    # if psu_info:
    #     print(json.dumps(psu_info, indent=2))

    # 5. Reboot PMC (Example: only sending the request, execute carefully)
    # response = client.reboot_pmc(graceful=True)
    # if response:
    #     print(f"Reboot response status: {response.status_code}")

    # 6. Factory Reset (Example: only sending the request, execute with **extreme caution**!)
    # response = client.factory_reset_pmc()
    # if response:
    #     print(f"Factory Reset response status: {response.status_code}")
"""
