"""Dataclass and interface definitions for MES implementations."""

import abc
from dataclasses import dataclass
from typing import Optional

from dataclasses_json import LetterCase, dataclass_json


@dataclass_json(letter_case=LetterCase.CAMEL)
@dataclass
class DutInfo:
    """Basic attributes to describe a DUT (Device Under Test).

    Args:
        serial (str): Serial Number of DUT
        part (str): Part Number of DUT
        station (str): Name of Factory Station
        operation (str): Name of Task Sequence being ran
        operator (str): Name of Operator running test
    """

    serial: str = ""
    part: str = ""
    station: str = ""
    operation: str = ""
    operator: str = ""


@dataclass_json(letter_case=LetterCase.CAMEL)
@dataclass
class TestReport:
    """Basic attributes to describe a stripped test report summary for generic MES interface.

    Args:
        dut_info (DutInfo): Description of Device Under Test
        start (str): Start Time of Test
        duration (float): Duration of Test in seconds
        result (bool): If True, test was successful, else False
        msg (str): Description of failure
    """

    __test__ = False  # avoid collection during unit tests

    dut_info: DutInfo
    start: str = ""
    duration: float = 0.0
    result: bool = False
    errmsg: str = ""
    failed_tid: Optional[str] = None
    failed_mid: Optional[str] = None


@dataclass_json(letter_case=LetterCase.CAMEL)
@dataclass
class MESValidationData:
    """Basic attributes to describe super set of MES Validation Data."""

    dut_info: DutInfo


@dataclass_json(letter_case=LetterCase.CAMEL)
@dataclass
class MESReportData:
    """Basic attributes to describe super set of stripped test report summary for generic MES interface."""

    test_report: TestReport


@dataclass
class MESValidateResult:
    """Get a valid response from mes system.

    Args:
        mes_data(dict): response dict received from mes system for a valid response
    """

    mes_data: dict


class BaseMESInterface(metaclass=abc.ABCMeta):
    """Base abstract interface to the MES system.

    Implementation Details:
    https://chargepoint.atlassian.net/wiki/spaces/EN/pages/4741365761/Initial+FactoryStand+CM-MES+Integrations

    TODO: Add a UNIT test for each of the MES class that inherits BaseMESInterface to check on each request/response.
    """

    @classmethod
    @abc.abstractmethod
    def from_station_config(cls, config: dict):
        """A class method to dynamically instantiate MES object from the dictionary within the config file.

        This method checks MES config definitions against expected before MES system instantiation.
        """
        raise NotImplementedError

    @abc.abstractmethod
    def mes_validate(self, validation_data: MESValidationData, disable_pn_check: bool):
        """A method to be called right after barcode scan.

        TODO: Implement a bool return logic to this call. None return type is also OK if NOT OK would throw exception.
        """
        raise NotImplementedError

    @abc.abstractmethod
    def mes_report(self, report_data: MESReportData, disable_pn_check: bool):
        """A method to be called to report the test result to MES at the end.

        TODO: Implement a bool return logic to this call. None return type is also OK if NOT OK would throw exception.
        """
        raise NotImplementedError
