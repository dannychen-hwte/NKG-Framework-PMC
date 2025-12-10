"""Sequence result and timing metrics collection file.

SequenceReportHandler class is responsible for keeping track of test data and timing metrics relevant to task
results/report summary. Handler class exposes protobuf conversion of current task to send intermediate results to the
Manger/GUI.

The separation of concerns for code related to reporting goes loosely as follows:
    - factorystand/lib/sequence.py:
        - Responsible for generating report data
        - Most data generation logic is carried out within TaskSequence, such as evaluation of measurements.
        - References to the rt_models.Report instance within this file should be limited.
            - Methods or properties within SequenceReprotHandler allow TaskSequence to insert/retrieve data to/from
              rt_models.Report.

    - factorystand/lib/sequence_report_handler.py:
        - Responsible for receiving data from TaskSequence and setting values to rt_models.Report.
        - In general, once data is passed to the report, it should be considered 'final'.
            - Exceptions exist for e.g. task/overall statuses, overwriting default SN/PN.
            - Data will be coerced into valid types, so often times primitive data types like str are valid for 'final'
              data, even if given type is not strictly the correct type for the field in SequenceReport.
        - SequenceReportHandler serves as a layer of abstraction to isolate TaskSequence execution from changes to the
          SequenceReport model. Said changes can be handled here.
        - Exposes data conversion methods (SequenceReport, protobuf) for runtime models to TaskSequence.

    - factorystand/lib/runtime_models.py:
        - Responsible for storing the data and converting data to SequenceReport at the end of the sequence.
            - This includes defining reasonable default values.
        - Responsible for holding most of the conversion logic to SequenceReport/protobuf.
"""
import time
from logging import getLogger
from pathlib import Path
from typing import Optional

import kgstand.lib.report.sequence_report as sr_models
import kgstand.lib.runtime_models as rt_models
from kgstand.lib.system import System

try:
    # Python 3.9+
    from zoneinfo import ZoneInfo
except ImportError:
    # Python 3.8
    from backports.zoneinfo import ZoneInfo


logger = getLogger(__name__)


# pylint: disable=assigning-non-slot
class SequenceReportHandler:
    """API for generating a SequenceReport object during the execution of a task sequence.

    This includes API methods to interact with result and metrics. All the attributes of the rt_models.Report object
    expected to be populated during the run time by the sequence executor.


    Attributes:
        report (rt_models.Report): Dataclass containing all test data.
        _sequence_monotonic_start_time (float): Monotonic timer start time of the sequence file that is being run.
        _current_task (rt_models.Task): Internal use only. Result data object that is being populated at runtime.
        _current_task_monotonic_start_time (float): Monotonic timer start time of the active task that is being run.
    """  # noqa: E501

    def __init__(self):
        """Instantiates a Report object, along with private instance variables for report generation."""
        self.report: rt_models.Report = rt_models.Report.model_construct()

        # Active run time task result object and execution timing metrics attributes
        self._sequence_monotonic_start_time: Optional[float] = None
        self._current_task: Optional[rt_models.Task] = None
        self._current_task_monotonic_start_time: Optional[float] = None

    # Public helper methods to be used within the TaskSequence class flow of operation.

    def begin_collecting(self, zone: str):
        """Captures start time for SequenceReport records.

        Report class initialization occurs in TaskSequence constructor that fires this to take care of timing metrics.

        Raises:
            ValueError: Missing tz_identifier info required for accurately determining UTC time.
        """
        # if not self.report.summary.tz_identifier:
        #     raise ValueError("Report summary 'tz_identifier' must be set, usually via 'set_summary_fields'")

        start_utc = System.utc_date_time()
        start_local = start_utc.astimezone(tz=ZoneInfo(zone))
        self.report.summary.start_utc = start_utc
        self.report.summary.start_local = start_local

        self._sequence_monotonic_start_time = time.monotonic()

    def set_summary_fields(self, **kwargs):
        """Set arbitrary summary fields.

        This method handles conversions SequenceReport naming conventions, e.g. the field
        'operator_name' will be interpreted as 'operator' when set in SRSummary.

        Args:
            **kwargs: Field names/values.

        Raises:
            ValueError: Invalid field name passed as kwarg.
        """
        for field_name, field_val in kwargs.items():
            if field_name == "operator_name":
                self.report.summary.operator = field_val
            else:
                setattr(self.report.summary, field_name, field_val)

    def task_result_creation(self, name: str, zone: str):
        """Initializes new task and sets its start time to current time.

        Args:
            name (str):  Name of the task.
        """
        task_start_utc = System.utc_date_time()
        task_start_local = task_start_utc.astimezone(tz=ZoneInfo(zone))
        self._current_task_monotonic_start_time = time.monotonic()
        self._current_task = rt_models.Task.model_construct(
            name=name,
            start_utc=task_start_utc,
            start_local=task_start_local
        )

    def add_measurement_to_current_task(self, measurement: rt_models.Measurement):
        """Appends a measurement to the current task.

        This function should be called within take_measurement to fill in status field.

        Args:
            measurement (rt_models.Measurement): Measurement to be added to task.

        Raises:
            ValueError: No task active.
        """
        if self._current_task is None:
            raise ValueError("Task must be active for measurement to be added.")
        self._current_task.measurements.append(measurement)

    def task_result_final_call(self, task_status: bool, exception_description: str = None,
                               consider_measurements_results: Optional[bool] = False):
        """Method invoked at end of task execution to record task run time duration and overall status.

        The current logic is if a task and task measurement post process does not raise an exception task is "PASSED".
        TENGs can write custom msg using 'add_msg_to_current_task' in a task, but if exception is provided, its value is
        overwritten.

        Args:
            task_status (bool): True: "Passed", False: "Failed"
            exception_description (str): The exception msg containing useful information on root cause of the failure.
            consider_measurements_results (Optional[bool]): If True, measurement results will be considered in overall
            task result for this report.
        """
        self._current_task.duration_ms = round((time.monotonic() - self._current_task_monotonic_start_time) * 1000)
        self._current_task.status = "Passed" if task_status else "Failed"

        if consider_measurements_results and any(measurement.status == "Failed"
                                                 for measurement in self._current_task.measurements):
            self._current_task.status = "Failed"

        if exception_description:
            self._current_task.message = exception_description
        self.report.task_results.append(self._current_task)

    def sequence_report_final_call(self, all_tasks_executed: bool):
        """A method that calculates the total run time and the overall status.

        Args:
            all_tasks_executed (bool): Whether or not all tasks completed. A value of False indicates that the sequence
                was stopped early, and should not be marked 'Passed'.
        """
        self.report.summary.duration_ms = round((time.monotonic() - self._sequence_monotonic_start_time) * 1000)
        self.report.summary.end_utc = System.utc_date_time()
        if all(task_result.status == "Passed" for task_result in self.report.task_results):
            self.report_status = "Passed" if all_tasks_executed else "Aborted"
        else:
            self.report_status = "Failed"

    # Property getters and setters for overall status, serial_number, and part_number

    @property
    def report_sn(self) -> str:
        """Getter for self.report.summary.serial_number."""
        return self.report.summary.serial_number

    @report_sn.setter
    def report_sn(self, sn: str):
        """Setter for self.report.summary.serial_number."""
        self.report.summary.serial_number = sn

    @property
    def report_pn(self) -> str:
        """Getter for self.report.summary.part_number."""
        return self.report.summary.part_number

    @report_pn.setter
    def report_pn(self, pn: str):
        """Setter for self.report.summary.part_number."""
        self.report.summary.part_number = pn

    @property
    def report_status(self) -> str:
        """Getter for self.report.summary.status."""
        return self.report.summary.status

    @report_status.setter
    def report_status(self, status: str):
        """Setter for self.report.summary.status."""
        self.report.summary.status = status

    # Report generation utility functions exposed to task sequence authors.

    def add_msg_to_current_task(self, msg: str):
        """Add a message to the report for a given task. Repeated calls overwrite message.

        Args:
            msg (str): A string containing a useful message about the task.
        """
        self._current_task.message = msg

    def add_sn_property_group(self, group: str, name: str, value: str, overwrite: bool = False):
        """Adds a property name/value pair to the property group 'group'.

        Args:
            group (str): Property group name.
            name (str): Property name.
            value (str): Property value.
            overwrite (bool): Whether or not to overwrite value if group + name already exist.

        Raises:
            ValueError: If the name: value pair already exists in the specified group and overwrite is set to False.
        """
        if (property_group := self.report.property_groups.get(group, None)):
            if (val := property_group.get(name, None)) and val != value and not overwrite:
                raise ValueError(f"Attempted to overwrite property group '{group}' name '{name}' value '{val}' "
                                 f"with value '{value}', and 'overwrite' is set to False.")
            else:
                property_group[name] = value
        else:
            self.report.property_groups[group] = {name: value}

    def add_msg_to_sequence_report(self, msg: str):
        """Adds text-based note to overall report. Repeated calls append additional notes.

        Args:
            msg (str): A string that may contain useful message about the sequence execution.
        """
        self.report.report_notes.append(msg)

    def add_attachment(self, absolute_path: Path):
        """Adds attachments file name or absolute file path could be provided.

        NOTE: Attachments added here are not removed automatically after sequence execution. For that reason, it's
        better to copy files to test_report_dir instead so cleanup is ensured.

        The use case for this function is to add attachments to specific reports during multi-DUT sequence execution.

        Args:
            absolute_path (Path): Absolute file path.

        Raises:
            ValueError: Path is not absolute.
        """
        absolute_path = Path(absolute_path)
        if not absolute_path.is_absolute():
            raise ValueError(f"Attachment path {absolute_path} is not absolute.")
        self.report.attachments.append(absolute_path)

    def report_to_sequence_report(self) -> sr_models.SequenceReport:
        """Convert internal report dataclass to Pydantic SequenceReport model.

        Automatically validates all data.
        """
        return self.report.to_sr_model()
