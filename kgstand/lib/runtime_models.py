"""Definitions of the data models used during sequence execution.

These will be translated into sr_models.SequenceReport at the end of the test. The purpose of these classes is to
provide a less strict landing spot for data generated during sequence execution, at which time we might not have all the
information required for a 'valid' SequenceReport.
"""
import abc
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, List, Optional

import pydantic

import kgstand.lib.report.sequence_report as sr_models


class UnvalidatedModel(metaclass=abc.ABCMeta):
    """Abstract base class used to define an unvalidated Pydantic model."""

    @abc.abstractmethod
    def to_sr_model(self) -> pydantic.BaseModel:
        """Converts instance to Pydantic model, validating data."""


class Comparator(Enum):
    """Comparator enum object that check_measurement method takes as an argument."""

    def __str__(self) -> str:
        """Pretty-print as value."""
        return str(self.value)

    NONE = "NONE"
    EQ = "EQ"
    NE = "NE"
    GT = "GT"
    LT = "LT"
    GE = "GE"
    LE = "LE"
    GTLT = "GTLT"
    GELE = "GELE"
    GELT = "GELT"
    GTLE = "GTLE"
    INC = "INC"

    def string_compatible_comparator(self) -> bool:
        """Returns True if comparator is one of Comparator.NONE, Comparator.EQ, Comparator.NE, Comparator.INC."""
        return self in (Comparator.NONE, Comparator.EQ, Comparator.NE, Comparator.INC)

    def upper_limit_in_use(self) -> bool:
        """Returns True if comparator type requires the upper limit to be defined."""
        return self in (Comparator.GTLT, Comparator.GELE, Comparator.GELT, Comparator.GTLE)


@dataclass
class Measurement(UnvalidatedModel):
    """This is the object to use as an input argument for measurement method.

    name Optional(str): Measurement description that will be displayed in the sequence report.
    comparator Optional(Comparator): Enum that specifies the comparison logic.
        NONE, "No comparison"
        EQ, "Numeric Measurement == Low Limit" (Also applicable to string value test)
        NE, "Numeric Measurement != Low Limit" (Also applicable to string value test)
        GT, "Numeric Measurement > Low Limit"
        LT, "Numeric Measurement < Low Limit"
        GE, "Numeric Measurement >= Low Limit"
        LE, "Numeric Measurement <= Low Limit"
        GTLT, "Numeric Measurement > Low Limit and < High Limit"
        GELE, "Numeric Measurement >= Low Limit and <= High Limit"
        GELT, "Numeric Measurement >= Low Limit and < High Limit"
        GTLE, "Numeric Measurement > Low Limit and <= High Limit"
        INC, "Include logic for string comparison" (Only applicable to string value test)
    numeric_measurement Optional(float): Measured numerical value.
    collector Optional(Callable): Method for the measurement to be taken.
    args: Optional(list): Arguments to pass to collector.
    kwargs Optional(dict): Dict: Keyword arguments to pass to collector.
    lower_limit Optional(float): Lower bound value for numerical measurement.
    upper_limit Optional(float): Upper bound value for numerical measurement.
    unit Optional(str): Measurement unit to be displayed in the final sequence report.
    string_measurement Optional(str): Measured string value.
    expected_string Optional(str): Expected string value to be checked against.
    """
    name: Optional[str] = "Measurement"
    comparator: Optional[Comparator] = Comparator.NONE
    numeric_measurement: Optional[float] = None
    collector: Optional[Callable] = None
    args: Optional[list] = None
    kwargs: Optional[dict] = None
    lower_limit: Optional[float] = None
    upper_limit: Optional[float] = None
    unit: Optional[str] = None
    string_measurement: Optional[str] = None
    expected_string: Optional[str] = None

    # additional fields filled in during measurement before passing to SequenceReportHandler
    status: Optional[str] = field(default=None, init=False)

    def to_sr_model(self) -> sr_models.SRMeasurement:
        """Converts a Measurement to SRMeasurement.

        SRMeasurement is a union type of SRStringMeasurement, SRNumericMeasurement, SRRangeMeasurement. One of those
        three types will actually be returned.

        Args:
            task_meas (Measurement): Measurement data collected during sequence execution.

        Returns:
            SRMeasurement: Measurement in a form compatible with SequenceReport data model.

        Raises:
            ValueError: If self.status is uninitalized.
        """
        if self.status is None:
            raise ValueError("Error converting Measurement to SequenceReport-compatible form. 'status' field is "
                             "unintialized. Make sure to use the TaskSequence::take_measurement API to populate "
                             "'status' field.")

        if self.comparator.upper_limit_in_use():
            comparator_min = sr_models.SRMinComparator(self.comparator.name[:2])
            comparator_max = sr_models.SRMaxComparator(self.comparator.name[2:])
            return sr_models.SRRangeMeasurement(
                name=self.name,
                measured=self.numeric_measurement,
                status=self.status,
                comparator_min=comparator_min,
                constraint_min=self.lower_limit,
                comparator_max=comparator_max,
                constraint_max=self.upper_limit,
                unit=self.unit
            )

        if self.string_measurement is not None:
            if self.comparator != Comparator.NONE:
                comparator = sr_models.SRStringComparator(self.comparator.name)
                constraint_value = self.expected_string
            else:
                comparator = sr_models.SRStringComparator.LOG
                constraint_value = None
            return sr_models.SRStringMeasurement(
                name=self.name,
                measured=self.string_measurement,
                status=self.status,
                comparator=comparator,
                constraint_value=constraint_value,
                unit=self.unit
            )

        if self.comparator != Comparator.NONE:
            comparator = sr_models.SRNumericComparator(self.comparator.name)
            constraint_value = self.lower_limit
        else:
            comparator = sr_models.SRNumericComparator.LOG
            constraint_value = None
        return sr_models.SRNumericMeasurement(
            name=self.name,
            measured=self.numeric_measurement,
            status=self.status,
            comparator=comparator,
            constraint_value=constraint_value,
            unit=self.unit
        )


@dataclass
class FactoryStandVersionInfo(UnvalidatedModel):
    """FactoryStand-specific version information attached to a TestReport.

    Optional fields:
        python_version (Optional[str]): Python version string.
        framework_version (Optional[str]): FactoryStand Framework version string.
        sequences_version (Optional[str]): FactoryStand Sequences version string.
    """
    python_version: Optional[str] = None
    framework_version: Optional[str] = None
    sequences_version: Optional[str] = None

    def to_sr_model(self) -> dict:
        """Convert version info to dictionary."""
        return {
            key: value for key, value in self.__dict__ if value is not None
        }


class Task(sr_models.SRTask, UnvalidatedModel):
    """Encapsulates task-specific data.

    Inherits all fields from sr_models.SRTask, see definition in factorystand_reporting/models/sequence_report.py.

    Config:
        validate_assignment == False: Do not check/coerce types during assignment.
        extras == "forbid": Raise exception if field is assigned that is not in model definition.

    Additional fields:
        start_local (Optional[datetime]): Local start time, as a naive datetime.

    Overwritten fields:
        measurements (List[Measurement]): List of Measurements. Differs from parent class field, since Measurements here
            consist of data given to TaskSequence::take_measurement. Will be parsed as sr_models.SRMeasurement on call
            to to_sr_model.
    """
    model_config = pydantic.ConfigDict(
        validate_assignment=False,
        extra="forbid"
    )

    start_local: Optional[datetime] = None
    measurements: List[Measurement] = pydantic.Field(default_factory=list)

    def to_sr_model(self) -> sr_models.SRTask:
        """Constructs sr_models.SRTask from instance data.

        Returns:
            sr_models.SRTask: Converted task data.

        Raises:
            ValueError: If duration_ms was not set.
        """
        # pylint: disable=not-an-iterable
        task_dict = self.__dict__.copy()
        del task_dict["start_local"]
        del task_dict["measurements"]
        return sr_models.SRTask(
            **task_dict,
            measurements=[meas.to_sr_model() for meas in self.measurements]
        )


class Summary(sr_models.SRSummary):
    """Top level info about the test report and UUT.

    Config:
        validate_assignment == False: Do not check/coerce types during assignment.
        extras == "forbid": Raise exception if field is assigned that is not in model definition.

    Additional fields:
        start_local (Optional[datetime]): Local start time, as a naive datetime.

    Overwritten fields:
        part_number (str): Sets default to 'PN'
        serial_number (str): Sets default to 'SN'
        operation (str): Sets default to 'Unspecified'
        operator (str): Sets default to 'Unspecified'
        status (str): Sets default to 'Failed'
        program_name (str): Sets default to 'FactoryStand'
        version_info (FactoryStandVersionInfo): Version information relevant to kgstand. Will be converted to a raw
            dict on conversion to sr_models.SRSummary.
    """
    model_config = pydantic.ConfigDict(
        validate_assignment=False,
        extra="forbid"
    )

    part_number: str = "PN"
    serial_number: str = "SN"
    operation: str = "Unspecified"
    operator: str = "Unspecified"
    status: str = "Failed"
    start_local: Optional[datetime] = None
    version_info: Optional[FactoryStandVersionInfo] = pydantic.Field(default_factory=FactoryStandVersionInfo)

    def to_sr_model(self) -> sr_models.SRSummary:
        """Constructs sr_models.SRSummary from instance data.

        Returns:
            sr_models.SRSummary: Converted summary.

        Raises:
            ValidationError: Parsing failed.
        """
        summary_dict = self.__dict__.copy()
        del summary_dict["version_info"]
        del summary_dict["start_local"]
        version_info_dict = {key: val for key, val in self.version_info.__dict__.items() if val is not None}
        return sr_models.SRSummary(
            **summary_dict,
            version_info=version_info_dict,
        )


class Report(sr_models.SequenceReport):
    """Encapsulates all data of the entire report.

    Config:
        validate_assignment == False: Do not check/coerce types during assignment.
        extras == "forbid": Raise exception if field is assigned that is not in model definition.

    Overwritten fields:
        summary (Summary): Report summary.
        task_results (List[Task]): List of individual task info.
    """
    model_config = pydantic.ConfigDict(
        validate_assignment=False,
        extra="forbid"
    )

    summary: Summary = pydantic.Field(default_factory=Summary.model_construct)
    task_results: List[Task] = pydantic.Field(default_factory=list)

    def to_sr_model(self) -> sr_models.SequenceReport:
        """Constructs sr_models.SequenceReport from instance data.

        Returns:
            sr_models.SequenceReport: Converted report.
        """
        # pylint: disable=not-an-iterable
        return sr_models.SequenceReport(
            report_uuid=self.report_uuid,
            summary=self.summary.to_sr_model(),
            task_results=[task.to_sr_model() for task in self.task_results],
            attachments=self.attachments,
            property_groups=self.property_groups,
            report_notes=self.report_notes
        )
