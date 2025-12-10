"""Defines the SequenceReport class, serving as the data model for FactoryStand test report data.

The prefix 'SR' is used for classes which are components in some way (submodel, Enum, etc) of the SequenceReport model.

Note:
    The definitions in this file comprise the SequenceReport model that will be used by both FactoryStand and 3rd
    parties to format and submit test reports to TE. Be careful when changing anything in this file!
"""
import uuid
from datetime import datetime
from enum import Enum
from logging import getLogger
from pathlib import Path
from typing import ClassVar, List, Mapping, Optional, Union
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, Field, field_validator, model_validator

from kgstand.lib.report.base_models import FactoryStandBaseModel, VersionedModel
from kgstand.lib.report.exceptions import ReportingBaseException

logger = getLogger(__name__)


class TestReportFieldException(ReportingBaseException):
    """Exception for invalid field information in TestReport."""

    pass


class SRStatus(str, Enum):
    """Used by SRTask, SRSummary, SRStringMeasurement, SRNumericMeasurement, and SRRangeMeasurement to describe status."""  # noqa: D, E501

    PASSED = "Passed"
    FAILED = "Failed"
    ABORTED = "Aborted"
    ERRORED = "Errored"
    SKIPPED = "Skipped"

    def __str__(self) -> str:
        """Pretty-print as value."""
        return self.value


class SRComparator(str, Enum):
    """Comparator base class."""

    def __str__(self) -> str:
        """Pretty-print as value."""
        return self.value

    def __name__(self) -> str:
        """Sets __name__ to Enum name."""
        return self.name


class SRStringComparator(SRComparator):
    """Comparator types for string measurements."""

    LOG = "LOG"
    EQ = "EQ"
    NE = "NE"
    INC = "INC"
    RE = "RE"


class SRNumericComparator(SRComparator):
    """Comparator types for numeric (integer or floating point) measurements."""

    LOG = "LOG"
    EQ = "EQ"
    NE = "NE"
    GT = "GT"
    LT = "LT"
    GE = "GE"
    LE = "LE"


class SRMinComparator(SRComparator):
    """Valid comparators for comparison with a minimum value."""

    GT = "GT"
    GE = "GE"


class SRMaxComparator(SRComparator):
    """Valid comparators for comparison with a maximum value."""

    LT = "LT"
    LE = "LE"


class SRStringMeasurement(FactoryStandBaseModel):
    """Records a string measurement.

    Required Attributes:
        name (str): Name of the measurement.
        measured (str): Measured value.
        status (SRStatus): Outcome of comparing the measurement against the limits.

    Optional Attributes:
        comparator (SRStringComparator): Expected relationship between 'measured' and 'constraint_value'.
        constraint_value (Optional[str]): Value 'measured' is compared against.
        mid (str): Measurement Identifier. A short string that can be used to uniquely identify a
            measurement, intended to be an aid in referencing external documentation.
    """

    name: str = Field(..., description="Name of the measurement.", min_length=1)
    measured: str = Field(..., description="String value of the measurement.")
    status: SRStatus = Field(
        ...,
        description=(
            "Status of the measurement. Any value other than 'Passed' or 'Skipped' should be interpreted as a "
            "failure."
        ),
    )

    comparator: SRStringComparator = Field(
        default=SRStringComparator.LOG,
        description=(
            "Describes how 'measured' should be compared to 'constraint_value'. Defaults to 'LOG', meaning no "
            "comparison should be performed"
        ),
    )
    constraint_value: Optional[str] = Field(
        default=None,
        description=(
            "Optional, but required if 'comparator' is not 'LOG'. What 'measured' is compared against. If "
            "'comparator' is 'INC', the measurement should be considered 'Passed' if 'constraint_value' is a "
            "substring of 'measured'. If 'comparator' is 'RE', this field will be interpreted as a regular "
            "expression, and the measurement should be considered 'Passed' if 'measured' matches said regex."
        ),
    )
    unit: Optional[str] = Field(default=None, description="Optional. Units of measured value.")
    mid: Optional[str] = Field(
        default=None,
        description=(
            "Measurement identifier. Optional, but encouraged to enable referencing test results to external "
            "documentation.  If utilized, this should be unique to the test sequence."
        ),
        json_schema_extra={"examples": ["M10001", "EC00001"]},
    )

    @model_validator(mode="after")
    def validate_constraint_if_non_log_comparator(self) -> "SRStringMeasurement":
        """Validator to ensure that constraint is not None if comparator is not LOG.

        Raises:
            ValueError: self.constraint_value is None and self.comparator is not 'LOG'.
        """
        if self.comparator != SRStringComparator.LOG and self.constraint_value is None:
            raise ValueError(
                f"Field 'constraint_value' is None, but comparator is not 'LOG': {self.comparator}"
            )
        return self


class SRNumericMeasurement(FactoryStandBaseModel):
    """Records a numeric measurement.

    Required Attributes:
        name (str): Name of the measurement.
        measured (float): Measured value.
        status (SRStatus): Outcome of comparing the measurement against the limits. Anything other than 'Passed' should
            be interpreted as a failure.

    Optional Attributes:
        comparator (Optional[SRNumericComparator]): Relationship between measured and constraint_value.
        constraint_value (Optional[float]): Compared against comparator.
        unit (Optional[str]): Unit of measure for the measured value and the limits.
        mid (str): Measurement Identifier. A short string that can be used to uniquely identify a
            measurement, intended to be an aid in referencing external documentation.
    """

    name: str = Field(..., description="Name of the measurement.", min_length=1)
    measured: float = Field(..., description="Numeric value measured.")
    status: SRStatus = Field(
        ...,
        description=(
            "Status of the measurement. Any value other than 'Passed' or 'Skipped' should be interpreted as a "
            "failure."
        ),
    )

    comparator: SRNumericComparator = Field(
        default=SRNumericComparator.LOG,
        description=(
            "Describes how 'measured' should be compared to 'constraint_value'. Defaults to 'LOG', meaning no "
            "comparison should be performed. Comparisons are of the form '{measured} {comparator} "
            "{constraint_value}'."
        ),
    )
    constraint_value: Optional[float] = Field(
        default=None,
        description=(
            "Optional, but required if 'comparator' is not 'LOG'. Compared against 'measured' using "
            "'comparator'."
        ),
    )
    unit: Optional[str] = Field(
        default=None,
        description="Optional. Units of measured value.",
        json_schema_extra={"examples": ["mV", "A", "kg"]},
    )
    mid: Optional[str] = Field(
        default=None,
        description=(
            "Measurement identifier. Optional, but encouraged to enable referencing test results to external "
            "documentation.  If utilized, this should be unique to the test sequence."
        ),
        json_schema_extra={"examples": ["M10001", "EC00001"]},
    )

    @model_validator(mode="after")
    def validate_constraint_if_non_log_comparator(self) -> "SRNumericMeasurement":
        """Validator to ensure that constraint is not None if comparator is not LOG.

        Raises:
            ValueError: self.constraint_value is None and self.comparator is not 'LOG'.
        """
        if self.comparator != SRNumericComparator.LOG and self.constraint_value is None:
            raise ValueError(
                f"Field 'constraint_value' is None, but comparator is not 'LOG': {self.comparator}"
            )
        return self


class SRRangeMeasurement(FactoryStandBaseModel):
    """Records a numeric measurement where the measured value is compared to the endpoints of a range of values.

    Required Attributes:
        name (str): Name of the measurement.
        measured (Union[str, float]): Numeric value measured.
        status (SRStatus): Outcome of comparing the measured against the limits. Anything other than 'Passed' or
            'Skipped' should be interpreted as a failure.
        constraint_min (float): Lower value of the range the 'measured' value will be compared against.
        comparator_min (SRMinCompatarator): Either 'GT' or 'GE'.
        constraint_max (float): Upper value of the range the 'measured' value will be compared against.
        comparator_max (SRMaxCompatarator): Either 'LT' or 'LE'.

    Optional Attributes:
        unit (Optional[str]): Unit of measure for the measured value and the limits.
        mid (str): Measurement Identifier. A short string that can be used to uniquely identify a
            measurement, intended to be an aid in referencing external documentation.
    """

    name: str = Field(..., description="Name of the measurement.", min_length=1)
    measured: float = Field(..., description="Numeric value measured.")
    status: SRStatus = Field(
        ...,
        description=(
            "Status of the measurement. Any value other than 'Passed' or 'Skipped' should be interpreted as a "
            "failure."
        ),
    )
    constraint_min: float = Field(
        ...,
        description=(
            "Lower value of the range the 'measured' value will be compared against. If the 'strict' field "
            "is true, then the comparision will be of the form {min} < {measured}. Else, the comparison "
            " will be of the form {min} <= {measured}."
        ),
    )
    comparator_min: SRMinComparator = Field(
        ...,
        description=(
            "Either 'GT' or 'GE'. If 'GE', measurement should pass if "
            "'measured' is equal to 'constraint_min'."
        ),
    )
    constraint_max: float = Field(
        ...,
        description=(
            "Upper value of the range the 'measured' value will be compared against. If the 'strict' field "
            "is true, then the comparision will be of the form {measured} < {max}. Else, the comparison "
            " will be of the form {measured} <= {max}."
        ),
    )
    comparator_max: SRMaxComparator = Field(
        ...,
        description=(
            "Either 'LT' or 'LE'. If 'LE', measurement should pass if "
            "'measured' is equal to 'constraint_max'."
        ),
    )

    unit: Optional[str] = Field(
        default=None,
        description="Optional. Units of measured value.",
        json_schema_extra={"examples": ["mV", "A", "kg"]},
    )
    mid: Optional[str] = Field(
        default=None,
        description=(
            "Measurement identifier. Optional, but encouraged to enable referencing test results to external "
            "documentation.  If utilized, this should be unique to the test sequence."
        ),
        json_schema_extra={"examples": ["M10001", "EC00001"]},
    )


SRMeasurement = Union[SRStringMeasurement, SRNumericMeasurement, SRRangeMeasurement]


class SRTask(FactoryStandBaseModel):
    """Encapsulates data for a test step.

    Required Attributes:
        name (str): Task name.
        status (SRStatus): Task status.
        start_utc (datetime): Task start time in UTC.
        duration_ms (int): Duration of test step in ms.

    Optional Attributes:
        measurements (List[SRMeasurement]): List of measurements taken for task.
        message (str): Task message. In case of failure, used to provide context on why the task
            failed. If no failure, can provide any additional info.
        tid (str): Task Identifier. A short string that can be used to uniquely identify a task,
            intended to be an aid in referencing external documentation.
    """

    name: str = Field(..., description="Test step name.", min_length=1)
    status: SRStatus = Field(
        ...,
        description=(
            "Test step status. Usually 'Passed' or 'Failed', but 'Errored', 'Aborted', "
            "and 'Skipped' are "
            "allowed as well."
        ),
    )
    start_utc: datetime = Field(
        ...,
        description="UTC start time for test step. If an aware datetime is passed, must not have a UTC offset.",
        title="Start UTC",
    )
    duration_ms: int = Field(..., description="Duration of test step in milliseconds.")

    measurements: List[SRMeasurement] = Field(
        default_factory=list,
        description="Optional. List of measurements taken during test step.",
        json_schema_extra={
            "examples": [
                [
                    {
                        "name": "Logging software version",
                        "measured": "v1.2.3",
                        "status": "Passed",
                        "comparator": None,
                    },
                    {
                        "name": "Software version check",
                        "measured": "v1.2.3-abcdef",
                        "status": "Passed",
                        "comparator": "INC",
                        "constraint_value": None,
                    },
                    {
                        "name": "Voltage check",
                        "measured": 10.1,
                        "status": "Failed",
                        "comparator": "LT",
                        "constraint_value": 8.0,
                        "unit": "V",
                    },
                    {
                        "name": "Voltage range check",
                        "measured": 5.1,
                        "status": "Passed",
                        "constraint_min": 0,
                        "comparator_min": "GT",
                        "constraint_max": 0,
                        "comparator_max": "LT",
                    },
                    {
                        "name": "Current range check",
                        "measured": 5.0,
                        "status": "Failed",
                        "constraint_min": 0,
                        "comparator_min": "GT",
                        "constraint_max": 5.0,
                        "comparator_max": "LT",
                        "unit": "mA",
                    },
                ]
            ]
        },
    )
    message: Optional[str] = Field(
        default=None,
        description="Optional, but encouraged for non 'Passed' test steps to write reason for failure here.",
        json_schema_extra={
            "examples": ["Task failed due to voltage out of bounds exception.", "Task skipped."]
        },
    )
    tid: Optional[str] = Field(
        default=None,
        description=(
            "Task identifier. Optional, but encouraged to enable referencing test results to external "
            "documentation.  If utilized, this should be unique to the test sequence."
        ),
        json_schema_extra={"examples": ["T10001", "SC00001"]},
    )

    @field_validator("start_utc")
    @classmethod
    def check_utc_offset(cls, start_utc: datetime) -> AwareDatetime:
        """Checks that if an aware datetime is passed in, its utcoffset is zero.

        Naive datetimes will be assumed to be in UTC.

        Args:
            start_utc (datetime): start_utc field

        Returns:
            AwareDatetime: Input datetime with tzinfo set to UTC.
        """
        if start_utc.utcoffset():  # naive datetime will return None
            raise ValueError("Datetime provided with non-zero utcoffset.")
        return start_utc.replace(tzinfo=ZoneInfo("UTC"))


class SRSummary(FactoryStandBaseModel):
    """Summary of task sequence test information and UUT.

    Required Attributes:
        part number (str): UUT part number
        serial number (str): UUT serial number
        operation (str): Name of operation being performed (Initializer, FCT, etc.)
        test_fixture_identifier (str): Name of test fixture. Often the hostname of the PC.
        start_utc (datetime): UTC start time of test.
        tz_identifier (str): Local timezone where test was performed.
        duration_ms (int): Duration of test in ms.
        status (SRStatus): Overall test status.

    Optional Attributes:
        operator (str): Identifies who ran the test
        end_utc (datetime): UTC end time for test.
        program_name (str): Legacy field included for backwards compatiblity. Captures additional information similar
            to 'operation'.
        generic_version_info (Mapping[str, str]): Dictionary containing version information. FactoryStand version
            information should follow model defined in SRVersionInfo, and be added to this model with
            `add_fs_version_info`.
    """

    part_number: str = Field(..., description="UUT part number.", min_length=1)
    serial_number: str = Field(..., description="UUT serial number.", min_length=1)
    operation: str = Field(
        ...,
        description=(
            "Name of test operation. An 'operation' in this context should refer to the function of the test "
            "being performed, not necessarily the name of the test fixture (see 'test_fixture_identifier'), "
            "although these may overlap at times."
        ),
        min_length=1,
        json_schema_extra={"examples": ["FCT", "Finalizer"]},
    )
    test_fixture_identifier: str = Field(
        ...,
        description=(
            "Identifier of physical fixture where test was performed. A 'fixture' in this context should "
            "refer to a single testing setup, upon which one or more 'operations' may be performed. If test "
            "fixtures are duplicated, an identifying integer should be included in this field, e.g. '002'."
        ),
        min_length=1,
        json_schema_extra={"examples": ["ICT", "FCT"]},
    )
    start_utc: datetime = Field(
        ...,
        description="UTC start time of test. If an aware datetime is passed, must not have a UTC offset.",
        title="Start UTC",
    )
    tz_identifier: str = Field(
        ...,
        description=(
            "Time zone of location where test was performed. Specified by 'zone1970.tab' file found within "
            "tar archive hosted at https://www.iana.org/time-zones. Time zone should be one of the entries "
            "under the 3rd ('TZ') column of the 'zone1970.tab' file."
        ),
        json_schema_extra={"examples": ["Asia/Taipei", "Asia/Bangkok"]},
    )
    duration_ms: int = Field(..., description="Duration of entire test in milliseconds.")
    status: SRStatus = Field(
        ...,
        description=(
            "Overall status. Usually 'Passed' or 'Failed', but 'Errored', 'Aborted', and 'Skipped' are "
            "allowed as well."
        ),
    )

    operator: Optional[str] = Field(
        default=None, description="Optional. Operator that performed the test."
    )
    end_utc: Optional[datetime] = Field(
        default=None,
        description="Optional. UTC end time of test. If an aware datetime is passed, must not have a UTC offset.",
        title="End UTC",
    )
    program_name: Optional[str] = Field(
        default=None,
        description=(
            "Optional. Captures additional information in the same category as 'operation'. Legacy field "
            "included for backwards compatiblity."
        ),
    )
    version_info: Mapping[str, str] = Field(
        default_factory=dict,
        description="Optional. Generic version information specified as {name: value} pairs.",
        json_schema_extra={
            "examples": [{"framework_version": "a.b.c"},]
        },
    )

    @field_validator("start_utc")
    @classmethod
    def validate_start_utc(cls, start_utc: datetime) -> AwareDatetime:
        """Checks that if an aware datetime is passed in, its utcoffset is zero."""
        return cls._check_utc_offset(start_utc)

    @field_validator("end_utc")
    @classmethod
    def validate_end_utc(cls, end_utc: Optional[datetime]) -> Optional[AwareDatetime]:
        """Checks that if an aware datetime is passed in, its utcoffset is zero.

        If no datetime is passed, None is returned.
        """
        if end_utc is not None:
            return cls._check_utc_offset(end_utc)

    @staticmethod
    def _check_utc_offset(time_field: datetime) -> AwareDatetime:
        """Checks that if an aware datetime is passed in, its utcoffset is zero.

        Naive datetimes will be assumed to be in UTC.

        Args:
            time_field (datetime): Either 'start_utc' or 'end_utc' field, after pydantic parsing.

        Returns:
            AwareDatetime: Input datetime with tzinfo set to UTC.

        Raises:
            ValueError: If time_field has a nonzero UTC offset.
        """
        if time_field.utcoffset():  # naive datetime will return None
            raise ValueError("Datetime provided with non-zero utcoffset.")
        return time_field.replace(tzinfo=ZoneInfo("UTC"))


class SequenceReport(VersionedModel):
    """Encapsulates data for the entire test report and unit under test (UUT).

    Since this model inherits from VersionedModel, class var SCHEMA_VERSION controls the 'schema_version' field in JSON
    Schema generated and in the model itself.

    Required Attributes:
        report_uuid (uuid.UUID): UUID for test report.
        summary (SRSummary): Represents the UUT's report summary. Most UUT info goes here.
        task_results (List[SRTask]): List of individual task reports. At least one is required for a TestReport to be
            valid.

    Optional Attributes:
        property_groups (Mapping[str, Mapping[str, str]]): Additional info regarding the test/UUT.
        attachments (List[Path]): List of paths to attachments to report. Will be uploaded separately along with report.
        report_notes (List[str]): List of notes on overall report.
    """  # noqa: E501

    SCHEMA_VERSION: ClassVar[str] = "1.0.0"

    report_uuid: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        description="UUID for test report. One will be generated if not specified.",
    )
    summary: SRSummary = Field(
        ..., description="Overall report summary containing information on test/UUT."
    )
    task_results: List[SRTask] = Field(
        description="List of results of individual test steps. At least one SRTask required per report.",
        min_length=1,
        json_schema_extra={
            "examples": [
                [
                    {
                        "name": "setup",
                        "status": "Passed",
                        "start_utc": "2023-07-10T19:54:52.052428Z",
                        "duration_ms": 1000,
                    },
                    {
                        "name": "task_check_current",
                        "status": "Skipped",
                        "start_utc": "2023-07-10T19:54:53.052428Z",
                        "duration_ms": 1,
                        "message": "Task is skipped",
                    },
                    {
                        "name": "task_check_voltage",
                        "status": "Failed",
                        "start_utc": "2023-07-10T19:54:53.053428Z",
                        "duration_ms": 2123,
                        "measurements": [
                            {
                                "name": "voltage check",
                                "measured": 1.0,
                                "status": "Failed",
                                "comparator": "GT",
                                "constraint_value": 2.0,
                                "unit": None,
                            }
                        ],
                        "message": None,
                    },
                    {
                        "name": "teardown",
                        "status": "Passed",
                        "start_utc": "2023-07-10T19:54:55.176428Z",
                        "duration_ms": 100,
                    },
                ]
            ]
        },
    )

    attachments: List[Path] = Field(
        default_factory=list,
        description="Optional. List of paths to attachments to report. Will be uploaded separately along with report.",
    )
    property_groups: Mapping[str, Mapping[str, str]] = Field(
        default_factory=dict,
        description=(
            "Optional. Can contain additional information related to the UUT/test/fixture. Convenient landing "
            "spot for top level information that does not fit into the summary field. Structured into groups, "
            "which each contain sets of key/value pairs."
        ),
        json_schema_extra={
            "examples": [
                {"Assembly Information": {"UUT MAC Address": "12:34:56:78:9A:BC"}},
                {
                    "SecureBoot Configuration": {
                        "Initial State": "Disabled",
                        "Final State": "Enabled",
                    }
                },
            ]
        },
    )
    report_notes: List[str] = Field(
        default_factory=list,
        description=(
            "Optional. List of notes on overall report. Content type is purposefully left open ended. "
            "Landing spot for information that does not fit into 'property_groups' or 'summary' fields, such "
            "as report metadata."
        ),
        json_schema_extra={
            "examples": [
                [
                    "Report initially converted from other format.",
                    "Report generated by 3rd party.",
                    "Report upload failed.",
                ]
            ]
        },
    )
