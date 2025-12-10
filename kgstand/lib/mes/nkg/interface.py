"""This module implements the documentation provided by NKG for MES system implementation."""

import abc
from dataclasses import dataclass, field
from typing import Dict, List

from dataclasses_json import config, dataclass_json

from kgstand.lib.mes.interface import BaseMESInterface


@dataclass_json
@dataclass
class NkgApiInput:
    """Input to the NKG MES system API requests."""

    sn: str = field(default="", metadata=config(field_name="SN"))
    device_id: str = field(default="", metadata=config(field_name="DEVICE_ID"))
    db: str = field(default="", metadata=config(field_name="DB"))


@dataclass_json
@dataclass
class NkgResponse:
    """Response return by NKG MES system to requests."""

    status: str = field(default="1", metadata=config(field_name="Status"))
    message: str = field(default="", metadata=config(field_name="Message"))
    testrecord: List[Dict] = field(default_factory=list, metadata=config(field_name="TestRecord"))

    def __post_init__(self):
        """Validate the response received from NKG MES system."""
        if self.status != "0":
            raise ValueError(f"Not valid status received from NKG MES system -> {self.status} != 0")


@dataclass_json
@dataclass
class SaveResultInput:
    """Input to the save_test_result function."""

    serial_number: str = field(default="", metadata=config(field_name="SERIAL_NUMBER"))
    device_id: str = field(default="", metadata=config(field_name="DEVICE_ID"))
    db: str = field(default="", metadata=config(field_name="DB"))
    status: str = field(default="", metadata=config(field_name="STATUS"))
    date_in: str = field(default="", metadata=config(field_name="DATE_IN"))
    time_in: str = field(default="", metadata=config(field_name="TIME_IN"))
    cycle_time: str = field(default="", metadata=config(field_name="CYCLE_TIME"))
    attribute_values: List[Dict] = field(default_factory=list, metadata=config(field_name="ATTRIBUTE_VALUES"))
    fail_detail: str = field(default="null", metadata=config(field_name="FAIL_DETAIL"))


class NKGInterface(BaseMESInterface):
    """Abstract interface to the NKG MES system.

    Expected steps are as follows:
      1. go next
      2. perform tests
      3. send result
    """

    @abc.abstractmethod
    def go_next(self, gonext_data: NkgApiInput) -> NkgResponse:
        """Validate the serial number and route of DUT from NKG MES system.

        This is used to validate if the current Unit SN is in the right routing station.

        Parameter: gonext_data (NkgApiInput)

        Expected Output: result of API call
        """
        raise NotImplementedError

    @abc.abstractmethod
    def save_test_result(self, save_result_data: SaveResultInput) -> NkgResponse:
        """Save the test result to NKG MES system.

        Parameter: save_result_data (SaveResultInput)

        Expected Output: result of API call
        """
        raise NotImplementedError

    @abc.abstractmethod
    def get_test_history(self, test_history_data: NkgApiInput) -> NkgResponse:
        """Get the test history from NKG MES system for given SN and station.

        This is used to validate if the current Unit SN is in the right routing station.

        Parameter: test_history_data (NkgApiInput)

        Expected Output: result of API call
        """
        raise NotImplementedError

    @abc.abstractmethod
    def get_test_result(self, test_result_data: NkgApiInput) -> NkgResponse:
        """Get the test result from NKG MES system for given SN and station.

        Parameter: test_result_data (NkgApiInput)

        Expected Output: result of API call
        """
        raise NotImplementedError

    @abc.abstractmethod
    def get_key_result(self, key_data: NkgApiInput) -> NkgResponse:
        """Get the key result from NKG MES system for given SN and station.

        Parameter: key_data (NkgApiInput)

        Expected Output: result of API call
        """
        raise NotImplementedError
