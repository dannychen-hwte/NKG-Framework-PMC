"""This module defines the NKG MES system implementation for validating and saving result."""

import json
from dataclasses import asdict
from datetime import datetime
from enum import Enum
from logging import Logger, getLogger
from typing import Dict, List, Optional, Union

import requests
from requests.exceptions import RequestException

from kgstand.lib.http_client import RetriableHttpClient
from kgstand.lib.mes.exceptions import MESError, MESValidationError
from kgstand.lib.mes.interface import MESReportData, MESValidateResult, MESValidationData
from kgstand.lib.mes.nkg import interface

logger = getLogger(__name__)


class NkgApi(Enum):
    """API requests to NKG MES system."""

    GO_NEXT = "GoNext"
    GET_KEY_RESULT = "GetKeyResult"
    GET_TEST_HISTORY = "GetTestHistory"
    GET_TEST_RESULT = "GetTestResult"
    SAVE_TEST_RESULT = "SaveTestResult"


class NKG(interface.NKGInterface):
    """REST interface implementation used for communicating with NKG MES system."""

    def __init__(
        self,
        *args,
        base_url: str = "http://10.51.64.67/",
        logr: Optional[Logger] = None,
        database: str = "CCETDB",
        skip_report_if_validate_fail: bool = True,
        attributes: Optional[List[Dict]] = None,
        **kwargs,
    ):
        """NKG MES class.

        Args:
            *args (): args
            base_url (str): Web Server URL
            logr (Optional[Logger]): If defined uses task sequence logger instead of local logger
            database (str): database name to be provided to NKG MES system request
            skip_report_if_validate_fail (bool): skip sending out an MES Report if any call to
                MES validate fails.
            attributes (Optional[List[Dict]]): attributes defiend in config file used by NKG MES system
            **kwargs (): kwargs
        """
        self.log = logr if logr is not None else logger
        self.log.info(f"NKG MES initialization with base url: {base_url}")
        self._base_url = base_url
        self._client: requests.Session = RetriableHttpClient(*args, **kwargs)
        self.db = database
        self.skip_report_if_validate_fail = skip_report_if_validate_fail
        self.attr_values = attributes

        # Flag to indicate the mes_validate call was successful.  Decired behavior of this MES is
        # tonot send out the final test result if route validation fails.
        self.dut_validated = False

    @classmethod
    def from_station_config(cls, config: dict, logr: Optional[Logger] = None):
        """Method to be called from module load_mes_from_config method to dynamically load the class.

        Args:
            config (dict): mes_system dictionary data retrieved from the configuration file
            logr (Optional[Logger]): Sequence logger for logging messages
        """
        return cls(
            base_url=config.get("base_url", "http://lp4web69/"),
            database=config.get("db", "CCETDB"),
            skip_report_if_validate_fail=config.get("skip_report_if_validate_fail", False),
            attributes=config.get("attributes_values", None),
            logr=logr,
        )

    def go_next(self, gonext_data: interface.NkgApiInput) -> interface.NkgResponse:
        """Checks on SN.

        Args:
            gonext_data (interface.NkgApiInput): data to be sent to GoNext API call

        Raises:
            MESError: If connection refused or timeout with NKG MES system
            MESValidationError: If not valid response received from NKG MES system

        Returns:
            (Optional[interface.NkgResponse): response received from NKG MES system
        """
        resp = self._make_nkg_request(gonext_data, gonext_data.sn, gonext_data.device_id, NkgApi.GO_NEXT)
        return self._validate_response(resp)

    def save_test_result(self, save_result_data: interface.SaveResultInput) -> interface.NkgResponse:
        """Save the result to NKG MES system.

        Args:
            save_result_data (interface.SaveResultInput): report data to be sent to NKG MES system

        Raises:
            MESError: If connection refused or timeout with NKG MES system
            MESValidationError: If not valid response received from NKG MES system

        Returns:
            (interface.NkgResponse): response received from NKG MES system
        """
        resp = self._make_nkg_request(
            save_result_data, save_result_data.serial_number, save_result_data.device_id, NkgApi.SAVE_TEST_RESULT
        )
        return self._validate_response(resp)

    def get_test_history(self, test_history_data: interface.NkgApiInput) -> interface.NkgResponse:
        """Get the test history from NKG MES system for given SN and station.

        Args:
            test_history_data (interface.NkgApiInput): input data to be sent to NKG MES system for
                                                         getting test history

        Raises:
            MESError: If connection refused or timeout with NKG MES system
            MESValidationError: If not valid response received from NKG MES system

        Returns:
            (interface.NkgResponse): response received from NKG MES system
        """
        resp = self._make_nkg_request(
            test_history_data, test_history_data.sn, test_history_data.device_id, NkgApi.GET_TEST_HISTORY
        )
        return self._validate_response(resp)

    def get_test_result(self, test_result_data: interface.NkgApiInput) -> interface.NkgResponse:
        """Get the test result from NKG MES system for given SN and station.

        Args:
            test_result_data (interface.NkgApiInput): input data to be sent to NKG MES system for
                                                        getting test result

        Raises:
            MESError: If connection refused or timeout with NKG MES system
            MESValidationError: If not valid response received from NKG MES system

        Returns:
            api_result (interface.NkgResponse): response received from NKG MES system
        """
        resp = self._make_nkg_request(
            test_result_data, test_result_data.sn, test_result_data.device_id, NkgApi.GET_TEST_RESULT
        )
        return self._validate_response(resp)

    def get_key_result(self, key_data: interface.NkgApiInput) -> interface.NkgResponse:
        """Get the key result from NKG MES system for given SN and station.

        Args:
            key_data (interface.NkgApiInput): input data to be sent to NKG MES system for
                                                getting key result

        Raises:
            MESError: If connection refused or timeout with NKG MES system
            MESValidationError: If not valid response received from NKG MES system

        Returns:
            api_result (interface.NkgResponse): response received from NKG MES system
        """
        resp = self._make_nkg_request(key_data, key_data.sn, key_data.device_id, NkgApi.GET_KEY_RESULT)
        return self._validate_response(resp)

    def _fill_save_result_data(self, report_data: MESReportData, disable_pn_check: bool) -> interface.SaveResultInput:
        """Fill the task sequence result to be sent to NKG MES System.

        Args:
            report_data (MESReportData): Super set of stripped test report summary.

        Returns:
            save_result_data (interface.SaveResultInput): Save result data
        """
        input_datetime = datetime.fromisoformat(report_data.test_report.start)
        date_in = input_datetime.strftime("%m/%d/%Y")
        time_in = input_datetime.strftime("%H:%M:%S")
        sn_data = report_data.test_report.dut_info.serial if disable_pn_check else f"{report_data.test_report.dut_info.serial},{report_data.test_report.dut_info.part}"
        status = "PASS" if report_data.test_report.result else "FAIL"
        attr_dict_list = [{"ATTRIBUTE_NAME": "PASS_FAIL", "DETAIL_VALUES": status}]
        save_result_data = interface.SaveResultInput(
            serial_number=sn_data,
            device_id=report_data.test_report.dut_info.station,
            db=self.db,
            status=status,
            date_in=date_in,
            time_in=time_in,
            cycle_time=report_data.test_report.duration,
            attribute_values=attr_dict_list,
        )
        tid = report_data.test_report.failed_tid
        mid = report_data.test_report.failed_mid
        msg = report_data.test_report.errmsg
        if not report_data.test_report.result:
            failed_id = ""
            if mid is not None and tid is not None:
                failed_id = f"[{tid}-{mid}] "
            elif mid is not None:
                failed_id = f"[{mid}] "
            elif tid is not None:
                failed_id = f"[{tid}] "
            save_result_data.fail_detail = f"{failed_id}{msg}"
        return save_result_data

    def _make_nkg_request(
        self, input_data: Union[interface.NkgApiInput, interface.SaveResultInput], sn, device_id, api: NkgApi
    ) -> Optional[requests.Response]:
        """Make request to NKG MES system for given SN and station.

        Args:
            input_data (interface.NkgApiInput): input data to be sent to NKG MES system for making request
            api (NkgApi): name of API to be call
        Returns:
            resp (Optional[requests.Response]): response received from NKG MES system

        Raises:
            MESError: If connection refused or timeout with NKG MES system
        """
        try:
            self.log.info(f"Call {api.value} API with data: {input_data}")
            resp = self._client.post(f"{self._base_url}/{api.value}", data=input_data.to_json(), timeout=20)
            resp.raise_for_status()
        except RequestException as ex:
            raise MESError(
                f"Not able to get response for {api.value} from NKG MES system at url: {self._base_url}"
                f" to get  for serial number: {sn} at station: {device_id}"
            ) from ex
        return resp

    def _validate_response(self, received_resp: requests.Response) -> interface.NkgResponse:
        """Validate the response received from NKG MES system for an API request.

        Args:
            received_resp (requests.Response): received response from NKG MES system

        Raises
            MESValidationError: If not valid response received from NKG MES system

        Returns:
            api_result (interface.SaveResultInput): response received from NKG MES system API
        """
        if received_resp.status_code != 200:
            raise MESValidationError(
                f"Not Valid response received from NKG MES API request -> " f"{received_resp.status_code} != 200"
            )
        try:
            returned_dict = {key.lower(): value for key, value in json.loads(received_resp.text.strip()).items()}
            self.log.info(f"Response from NKG MES system: {returned_dict}")
            api_result = interface.NkgResponse(**returned_dict)
        except (TypeError, ValueError) as ex:
            raise MESValidationError("Not Valid response received from NKG MES API request") from ex
        return api_result

    def mes_validate(self, validation_data: MESValidationData, disable_pn_check: bool) -> Optional[MESValidateResult]:
        """A BaseMESInterface Class method to be called after barcode scan within TaskSequence.

        Args:
            validation_data (MESValidationData): Super set of MES DUT Validation Data.

        Returns:
            Optional[MESValidateResult]: Result indicates validation of DUT for given serial number

        Raises:
            MESError: If connection refused or timeout with NKG MES system
            MESValidationError: DUT is not validated from NKG MES system for given serial number and station

        """
        self.dut_validated = False
        sn_data = validation_data.dut_info.serial if disable_pn_check else f"{validation_data.dut_info.serial},{validation_data.dut_info.part}"
        valid_result = self.go_next(
            gonext_data=interface.NkgApiInput(sn=sn_data, device_id=validation_data.dut_info.station, db=self.db)
        )
        self.dut_validated = True
        return MESValidateResult(mes_data=asdict(valid_result))

    def mes_report(self, report_data: MESReportData, disable_pn_check: bool) -> Optional[MESValidateResult]:
        """A BaseMESInterface Class method to be called when mes system detect within TaskSequence.

        Args:
            report_data (MESReportData): Super set of stripped test report summary.

        Returns:
            Optional[MESValidateResult]: Result indicates saving of DUT result for giver serial number

        Raises:
            MESError: If connection refused or timeout with NKG MES system
            MESValidationError: DUT result is not saved at NKG MES system for given serial number
        """
        if self.skip_report_if_validate_fail is True and self.dut_validated is False:
            return MESValidateResult(mes_data="validation failed, no report sent")
        else:
            valid_result = self.save_test_result(save_result_data=self._fill_save_result_data(report_data, disable_pn_check))
            return MESValidateResult(mes_data=asdict(valid_result))
