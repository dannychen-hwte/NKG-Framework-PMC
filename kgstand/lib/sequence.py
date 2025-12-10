import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from collections import namedtuple
from copy import copy, deepcopy
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import Enum
from logging import Logger, getLogger
from pathlib import Path
from typing import Any, Callable, List, Optional, Type, Union

import json5

import kgstand.exceptoins.exceptions as ex
import kgstand.lib.runtime_models as rt_models
from kgstand.lib.config_validator import ConfigType, ConfigValidator, ConfigValidatorException
from kgstand.lib.mes import SupportedMESSystems, load_mes_from_config
from kgstand.lib.mes.exceptions import MESConfigException, MESError, MESValidationError
from kgstand.lib.mes.interface import (BaseMESInterface, DutInfo, MESReportData, MESValidationData,
                                       TestReport)
from kgstand.lib.sequence_report_handler import SequenceReportHandler
from kgstand.lib.socket_server import MessageFormat, MessageType, SocketClient, SocketServer
from kgstand.lib.system import System
from kgstand.utils.ftp_util import FtpClient, FtpClientInfo
from kgstand.utils.package_util import PackageVersion

logger = getLogger(__name__)

DEFAULT_OVERRIDES = [
    "task_sequence",
    "continue_on_failure",
    "disable_teardown",
    "disable_teardown_on_failure",
    "db_configs",
    "localhost_upload_dir",
    "mes_enable",
    "mes_system",
    "debug_mode",
    "development_limit_file_path",
    "auto_update",
    "upload_report_enable",
    "disable_pn_check"
]

TASK_PREFIX = "task_"
SEARCH_ORDINAL_REJEX = r"(?<=_)(.*?)(?=_)"
NOARG = object()


class TaskLogHandler(logging.StreamHandler):

    def __init__(self, seq):
        logging.StreamHandler.__init__(self)

        self._seq = seq

    def emit(self, record):
        message = self.format(record)
        self._seq._send_msg(MessageFormat("", MessageType.REPORT_EVENT, message, ""))


class ReportingStatus(Enum):

    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


@dataclass
class ReportingResult:

    handler: SequenceReportHandler
    status: ReportingStatus


@dataclass
class BarcodeScannerRegex:

    # Part_number_length: Union[int, list[int]]
    part_number_length = 15
    serial_number_length = 12
    part_number_regex = r"\d{2}-\w{1}\d{5}-\w{1}\d{1}-\w{2}"
    serial_number_regex = r"\w{{{}}}".format(re.escape(str(serial_number_length)))

class BarcodeScan(Enum):
    """All allowed logics for barcode scan API argument for 'max_number_of_duts' and 'skip_barcode_string' retrieval.

    CONSTRUCTOR: reads from the constructor
    CONFIGURATION: reads from the configuration file
    """

    CONSTRUCTOR = "CONSTRUCTOR"
    CONFIGURATION = "CONFIGURATION"

def MultiDutSN(func: Callable):
    """Used as a decorator for multi-dut versions of task_measurement and montior_measurement methods.

    Args:
        func (Callable): Function to wrap.
    """

    def _func_mdut(self, meas_args: Union[TaskMeasurement, List[TaskMeasurement]], sn: Optional[str] = NOARG, **kwargs):
        """Wrapper to the take_measurement method.

        Get serial numbers from the sequence reports when not specified.

        Args:
            self: Reference to TaskSequence calling wrapped func.
            meas_args: Passed to func (see TaskSequence methods task_measurement).
            sn: DUT SN (see TaskSequence methods task_measurement).
            **kwargs: Rest of args to TaskSequence::take_measurement
        """
        if sn is not NOARG:
            func(self, meas_args, sn, **kwargs)
        elif self._single_execution_checker_with_task_name(None):
            func(self, meas_args, None, **kwargs)
        else:
            for report_handler in self._seq_report_handlers:
                func(self, meas_args, report_handler.report_sn, **kwargs)

    return _func_mdut

def get_task_ordinal(name: str) -> int:
    match = re.search(SEARCH_ORDINAL_REJEX, name)
    if match:
        try:
            return int(match[0])
        except ValueError as excn:
            raise SyntaxError(f"task function name {name} has invalid ordinal - " f"{match[0]}") from excn
    raise SyntaxError(f"task function name {name} invalid - no ordinal found")


def parse_2d_scanner_input(barcode: str, disable_pn_check: bool) -> namedtuple:
    res = namedtuple("PCBABarcodeInfo", "serial_number part_number")

    if disable_pn_check:
        res.serial_number = barcode
        res.part_number = "N"
        if len(res.serial_number) != BarcodeScannerRegex.serial_number_length:
            raise ex.BarcodeScannerParseError(
                f"Serial number length wrong size, expected: "
                f"{BarcodeScannerRegex.serial_number_length} chars, found: "
                f"{len(res.serial_number)}"
            )

        if not re.compile(BarcodeScannerRegex.serial_number_regex).search(res.serial_number):
            raise ex.BarcodeScannerParseError(
                f"Failed to match serial number: '{res.serial_number}' to regex pattern: "
                f"'{re.compile(BarcodeScannerRegex.serial_number_regex).pattern}'"
            )
        logger.info(f"Successful Scan: 'Serial: {res.serial_number}, Part: {res.part_number}'")
        return res

    sections = barcode.split(",")
    expected_section_count = 2
    parts_count = len(sections)

    if not parts_count == expected_section_count:
        raise ex.BarcodeScannerParseError(
            f"Not a proper SN and PN, split on ',' returned: {parts_count} sections, "
            f"but was expecting: {expected_section_count} parts! Received: {barcode}"
        )

    res.serial_number = sections[0]
    res.part_number = sections[1]

    pnum_len = len(res.part_number)
    if isinstance((pnum_spec := BarcodeScannerRegex.part_number_length), int):
        pnum_spec = [pnum_spec]
    if pnum_len not in pnum_spec:
        raise ex.BarcodeScannerParseError(
            f"Part number length wrong size, expected: {BarcodeScannerRegex.part_number_length} chars,"
            f" found: {pnum_len}"
        )

    if not re.compile(BarcodeScannerRegex.part_number_regex).search(res.part_number):
        raise ex.BarcodeScannerParseError(
            f"Failed to match part number: '{res.part_number}' to regex pattern: "
            f"'{re.compile(BarcodeScannerRegex.part_number_regex).pattern}'"
        )

    if len(res.serial_number) != BarcodeScannerRegex.serial_number_length:
        raise ex.BarcodeScannerParseError(
            f"Serial number length wrong size, expected: "
            f"{BarcodeScannerRegex.serial_number_length} chars, found: "
            f"{len(res.serial_number)}"
        )

    if not re.compile(BarcodeScannerRegex.serial_number_regex).search(res.serial_number):
        raise ex.BarcodeScannerParseError(
            f"Failed to match serial number: '{res.serial_number}' to regex pattern: "
            f"'{re.compile(BarcodeScannerRegex.serial_number_regex).pattern}'"
        )

    logger.info(f"Successful Scan: 'Serial: {res.serial_number}, Part: {res.part_number}'")

    return res


@dataclass
class FactoryStandTask:
    function: Callable
    name: Optional[str] = None
    alt_name: Optional[str] = None
    ordinal: Optional[int] = None
    args: Optional[tuple] = ()
    kwargs: Optional[dict] = field(default_factory=dict)


Comparator = rt_models.Comparator
TaskMeasurement = rt_models.Measurement

class TaskSequence:
    """All Test task should inherit TaskSequence class."""
    SCAN_ATTEMPTS = 3
    DISABLE_SCAN_CONFIRMATION = True
    DATABASE_UPLOAD_ALL = False
    SINGLE_EXECUTION_PREFIX = "single_execution_"
    DELETE_ORIGINAL_ATTACHMENT = False

    def __init__(self, global_config_path: str, sockethost: str = "127.0.0.1",
                 port=6666, test_report_dir: str = None, max_number_of_duts: int = 1,
                 ftp_client_info: FtpClientInfo = None, skip_barcode_string: str = "skip",):
        self._ftp_client_info = ftp_client_info
        self.user_input_images_base_url = None
        self._user_input_config = None
        self.user_input_config_filename = None
        self.CONTINUE_ON_FAILURE = False
        self.CONTINUE_ON_MULTI_DUT_FAILURE = False
        self.DISABLE_TEARDOWN = False
        self.DISABLE_TEARDOWN_ON_FAILURE = False
        self.DISABLE_PN_CHECK = False
        self._os = None
        self._tasks = []
        self._original_task_list = []
        self._logger = logging.getLogger(f"{__name__}-seq")
        self._global_config_path = global_config_path
        self._global_config = None
        self._sock = None
        self._log_hdlr = None
        self._file_handler = None
        self._task_config = None
        self._limit_config = None
        self._task_limit_file_path_tempdir = None
        self._pre_defined_ui_config = None
        self._last_user_input_msg = None
        self._sequence_runner_thread = None
        self._last_task_name = None
        self._stop_requested = False
        self._default_limit_file_in_use = None
        self.serial_number = None
        self.part_number = None
        self._active_iteration_number = 1
        self._modified_single_task_list_length = 0
        self._task_execution_counter = 0
        self._current_dut_index = ""
        if max_number_of_duts <= 0:
            raise ex.FactoryStandBaseException("'max_number_of_duts' argument needs to be at least 1 or greater.")

        self._max_number_of_duts = max_number_of_duts
        self._skip_barcode_string = skip_barcode_string
        self._seq_report_handlers: List[SequenceReportHandler] = [
            SequenceReportHandler() for _ in range(self._max_number_of_duts)
        ]

        self._test_report_dir = test_report_dir
        if self._test_report_dir is None:
            date_str = datetime.now().strftime("%Y-%m-%d")
            self._test_report_dir = f"{tempfile.gettempdir()}/nkg/{date_str}/{uuid.uuid4()}"
            os.makedirs(self._test_report_dir, exist_ok=True)

        # self.server = SocketServer(host=sockethost, port=port)
        # self.server_thread = threading.Thread(target=self.server.accept_connection, daemon=True)
        # self.server_thread.start()
        # self.server.set_message_received_callback(self.on_message_received_from_client)
        # Give the server some time to start
        # time.sleep(1)
        self._multi_mes_validate_response = {}
        self._barcodes_scanned = False
        self._scanned_sn_set = set()
        self._empty_scan_counter = 0
        self._message_send_lock = threading.Lock()
        self._user_input_event = threading.Event()
        self._mes_system: BaseMESInterface = None

        self._setup_logging()
        self.client_socket = SocketClient(sockethost, port)
        self.client_socket.set_message_received_callback(self.on_message_received_from_server)

        self._handle_load_config_file()
        self._handle_start_task_execution()

    def is_json(self, message):
        try:
            json_object = json5.loads(message)
            return True, json_object
        except Exception:
            # logging.error(f"error json: {message}")
            return False, None

    # def on_message_received_from_client(self, received_message: str):
    #     self._logger.debug(f"client received message from server: {received_message}")

    #     messages = received_message.split("\n")

    #     for message in messages:
    #         is_valid_json, json_data = self.is_json(message)
    #         if is_valid_json:
    #             print(json_data)

    def on_message_received_from_server(self, message: str):
        self._logger.debug(f"client received message from server: {message}")
        json_data = json5.loads(message)
        received_msg = MessageFormat(**json_data)
        self._last_user_input_msg = received_msg

        if received_msg.type == MessageType.STOP_EVENT.value:
            self._stop_requested = True
        else:
            self._user_input_event.set()

    def _file_checker(
        self, file_path: Path, expected_json: bool, default_file_check: bool = False
    ) -> Union[None, dict, list]:
        if isinstance(file_path, Path):
            if file_path.exists():
                if self._test_report_dir:
                    if file_path.parent == self._test_report_dir:
                        self._logger.debug(f"{file_path} already within {self._test_report_dir}, manager process copied file.")
                    else:
                        original_file_base_name = file_path.name
                        temp_dir_file_base_name = "limit_file.conf" if expected_json else "predefined_ui.conf"
                        self._logger.debug(f"{temp_dir_file_base_name} is used instead of {original_file_base_name}")
                        shutil.copy(Path(file_path), Path(self._test_report_dir, temp_dir_file_base_name))
                with file_path.open(mode="r") as file:
                    file_content = json5.loads(file.read()) if expected_json else file.readlines()
                    dict_check = isinstance(file_content, dict) and expected_json
                    list_check = isinstance(file_content, list) and not expected_json
                    if file_content and (dict_check or list_check):
                        return file_content
                    else:
                        expected_type = "dict" if expected_json else "list"
                        raise ConfigValidatorException(
                            f"File checker did not find the expected type: {expected_type} "
                            f"for the file path: {file_path}, actual: {type(file_content)}"
                        )
            else:
                if not default_file_check and "MagicMock/get_config_value()" not in str(file_path):
                    raise FileNotFoundError(f"{file_path} is not a valid file path.")
        else:
            logger.warning(f"{file_path} provided is not a string/Path type. Ignored. Type: {str(type(file_path))}")

    def _conf_file_search(self, file_path: Optional[Path], config_key: str, expected_json: bool):
        default_location = False
        if file_path:
            # File path in here can only be the file in the temp log directory
            active_file_path = file_path
        elif (tmp := self.get_config_value(config_key, False)) is not None:
            active_file_path = Path(tmp)
        else:
            # Using parent instead of os.path.splitext(os.path.basename(self._task_config_file_path))[0]
            if expected_json:
                file_base_name = self._task_config_file_path.stem  # file name without extension
                file_name = f"{file_base_name}_limits.conf"
                active_file_path = Path(self._task_config_file_path.parent, file_name)
                default_location = True
            else:
                # Pre-defined UIs not allowed
                active_file_path = None

        file_content = self._file_checker(active_file_path, expected_json, default_location)

        if isinstance(file_content, dict) and expected_json:
            self._default_limit_file_in_use = default_location
            self._limit_config = file_content
            self._logger.info(
                f"Limit file has been found in a {'' if default_location else 'non-'}default location with"
                f"a content: {self._limit_config}"
            )
        elif isinstance(file_content, list) and not expected_json:
            self._pre_defined_ui_config = file_content
            self._logger.info(
                f"Pre-defined UI file has been found in a {'' if default_location else 'non-'}default location "
                f"with a content {self._pre_defined_ui_config}"
            )
        else:
            self._logger.debug(f"No {'limit_file' if expected_json else 'Pre_Defined_User_Input_File'} has been found.")

    def _limit_file_check(self):
        self._conf_file_search(self._task_limit_file_path_tempdir, "development_limit_file_path", True)
        if self._limit_config:
            try:
                ConfigValidator(ConfigType.LIMITS_SCHEMA).validate(self._limit_config)
            except ConfigValidatorException as excn:
                self._logger.error(f"Invalid limit file JSON schema - {excn}, dropping msg")
                raise

    def _handle_load_config_file(self):
        """Parse and validate the incoming global configuration."""
        self._os = System.uname_to_str()
        # print(f"OS is: {self._os}")

        # if self._task_config is None:
        #     logger.error("Task configuration must be loaded before global, dropping msg")
        #     return

        with open(self._global_config_path, "r") as f:
            self._global_config = json5.loads(f.read())

        # config = self._global_config_path
        # print(config)
        # try:
        #     configdict = json.loads(config)
        #     print(configdict)
        # except json.JSONDecodeError as excn:
        #     print(f"Invalid global config - {excn}, dropping msg")
        #     raise

        # if not isinstance(configdict, dict):
        #     logger.error("global config not a dict, dropping msg")
        #     raise ValueError("Global config is not a valid JSON dictionary.")

        self._logger.info(f"Global config set - {self._global_config }, obtaining ")

        # The content of the task_config file can also be read from here by calling read_config
        # Currently read_config call is made from the executor.py file before the connection
        # This path reading is only necessary for task_Sequence directory detection to look for files
        sequence_path: Path = self._global_config.get("task_sequence", None)
        # if sequence_path is None:
        #     raise ValueError("global config must have key 'task_sequence' populated")

        # if Path.exists(sequence_path) is False:
        #     raise FileNotFoundError(f"There is no file found in {sequence_path}")

        # Being used to retrieve the default directory location of where the sequence file resides
        self._task_config_file_path = Path(sequence_path).with_suffix(".conf")
        try:
            content = Path(self._task_config_file_path).read_text(encoding="utf-8")
            self._task_config = json5.loads(content)
        except Exception as excn:
            self._logger.error(f"Invalid task config - {excn}, dropping msg")
            raise
        try:
            TaskSequence.validate_config(self._global_config, self._task_config)
        except ValueError as excn:
            self._logger.error(f"Invalid config - {excn}, dropping msg")
            raise

        self._set_config_fail_flags()

        self._limit_file_check()
        # self._user_input_file_check()
        self._obtain_report_data()
        self._setup_tasks()
        self._load_mes()

    @staticmethod
    def validate_config(global_config: dict, task_config: dict):
        if not isinstance(global_config, dict):
            raise ValueError("global_config must be a key-value mapping")
        if not isinstance(task_config, dict):
            raise ValueError("task_config must be a key-value mapping")

        if global_config.get("task_sequence", None) is None:
            raise ValueError("global config must have key 'task_sequence' populated, dropping msg")
        if "overrides" in global_config:
            raise ValueError("global config must not have key 'overrides', dropping msg")

        # Validate required overrides in task configuration
        overrides = task_config.get("overrides", {})
        if not isinstance(overrides, dict):
            raise ValueError("overrides must be a key-value mapping")
        for key, value in overrides.items():
            if value is None and global_config.get(key, None) is None:
                # If value is null in overrides it must be non-null in global config
                logger.info(f"'{key}' is a required override but not set or set to null in global config file")

        # Ensure no unauthorized overridden values
        for key, value in task_config.items():
            if key == "overrides":
                continue
            if key in global_config:
                raise ValueError(f"{key} is overridden in global config, and is not in overrides")

        # Checks if any global configuration variable defined that is not in task config overrides
        for key, value in global_config.items():
            if not (key in DEFAULT_OVERRIDES or key in overrides):
                raise ValueError(f"{key} is used in global config, it is not defined in task configuration overrides")

    def _set_config_fail_flags(self) -> None:
        if (val := self.get_config_value("continue_on_failure", raise_exception=False)) is not None:
            self.CONTINUE_ON_FAILURE = val

        if (val := self.get_config_value("disable_teardown", raise_exception=False)) is not None:
            self.DISABLE_TEARDOWN = val

        if (val := self.get_config_value("disable_teardown_on_failure", raise_exception=False)) is not None:
            self.DISABLE_TEARDOWN_ON_FAILURE = val

        if (val := self.get_config_value("continue_on_multi_dut_failure", raise_exception=False)) is not None:
            self.CONTINUE_ON_MULTI_DUT_FAILURE = val

        if (val := self.get_config_value("disable_pn_check", raise_exception=False)) is not None:
            self.DISABLE_PN_CHECK = val

    def _number_of_iterations_checker(self):
        original_length = len(self._tasks)
        self._original_task_list = copy(self._tasks)  # taking a shallow copy for original list reference
        logger.debug(f"Original length of the tasks before the number_of_iteration logic: {original_length}")
        if ((tmp := self.get_config_value("number_of_iteration", False)) is not None) and original_length > 0:
            # self.assertTrue(tmp >= 1, "Number of iteration defined should be equal or bigger than 1.")
            tmp = tmp - 1  # Many of iterations to add to the self._tasks list.
            if tmp > 0:
                if self.get_config_value("enable_loop_on_setup_teardown", False):
                    original_length += 2
                    self._tasks.insert(0, FactoryStandTask(self.setup, "setup"))
                    if not self.DISABLE_TEARDOWN:
                        self._tasks.append(FactoryStandTask(self.teardown, "teardown"))
                    else:
                        original_length -= 1
                    # Original length is being modified as the total number of the tasks needs to be updated for the
                    # modular arithmatic calculation that takes place in the active_iteration_number
                    self._tasks.extend([copy(self._tasks[i % original_length]) for i in range(tmp * original_length)])
                    # First setup and last teardown already been executed separately in _run_task_execution, dropping.
                    del self._tasks[0]
                    if not self.DISABLE_TEARDOWN:
                        del self._tasks[-1]
                else:
                    self._tasks.extend([copy(self._tasks[i % original_length]) for i in range(tmp * original_length)])
        self._modified_single_task_list_length = original_length

    def task_list(self) -> list:
        pass

    def setup(self):
        """Override this function to run logic at start of entire task sequence."""

    def teardown(self):
        """Override this function to run logic at end of entire task sequence."""

    def _setup_tasks(self):
        ordinals = {}
        tasks = []
        if (list_of_task_obj := self.task_list()) is not None:
            logger.info("The task_list() method is in use.")
            for method_obj in list_of_task_obj:
                if isinstance(method_obj, FactoryStandTask):
                    fstask = method_obj
                    if not callable(fstask.function):
                        raise SyntaxError(f"{fstask.function} not callable")
                    if not fstask.name:
                        fstask.name = fstask.function.__name__
                    tasks.append(fstask)
                    continue

                if not callable(method_obj):
                    raise SyntaxError(f"{method_obj} not callable")
                name = method_obj.__name__
                tasks.append(FactoryStandTask(method_obj, name))
            self._tasks = tasks
        else:
            for name in dir(self):
                if not name.startswith(TASK_PREFIX) or name.startswith("task_list"):
                    continue
                func = getattr(self, name)
                if not callable(func):
                    raise SyntaxError(f"{name} not callable")
                ordinal = get_task_ordinal(name)
                if ordinal in ordinals:
                    raise SyntaxError(f"Found tasks with duplicate Ordinals - {name}, {ordinals[ordinal]}")
                tasks.append(FactoryStandTask(function=func, name=name, ordinal=ordinal))

            # Sort Tasks by ordinal
            self._tasks = sorted(tasks, key=lambda x: x.ordinal)
        self._number_of_iterations_checker()

    def _send_msg(self, message: MessageFormat):
        """Send a message to the server."""
        with self._message_send_lock:
            self.client_socket.send_message(message)

    def _handle_start_task_execution(self):  # pylint: disable=unused-argument
        """Run the task sequence to completion."""
        self._sequence_runner_thread = threading.Thread(target=self._run_task_execution,
                                                        daemon=False)
        self._sequence_runner_thread.start()

    def end_task_execution(self):
        self._sequence_runner_thread.join(5)

    def _send_task_started(self):
        for report_handler in self._seq_report_handlers:
            report_handler.task_result_creation(self._last_task_name, "Asia/Bangkok")
        self._send_msg(MessageFormat(self._last_task_name, MessageType.START_TASK_EVENT, message="Task started", result=""))

    def _send_task_finished(self, success: bool, reason: str = None, final_call: bool = True):
        if final_call:
            for report_handler in self._seq_report_handlers:
                report_handler.task_result_final_call(success, reason, self.get_config_value(
                    "consider_measurements_results", raise_exception=False) is True)
        result = "Passed" if success else "Failed"
        self._send_msg(MessageFormat(self._last_task_name, MessageType.FINISH_TASK_EVENT, message=reason, result=result))

    def _send_log_ui(self, message: str = "", result: str = ""):
        self._send_msg(MessageFormat(self._last_task_name, MessageType.REPORT_EVENT, message=message, result=result))

    def _send_task_end(self, message: str = "", abort: bool = True):
        result = "Failed" if abort else "Passed"
        self._send_msg(MessageFormat(self._last_task_name, MessageType.SEQUENCE_FINISH_EVENT, message=message, result=result))

    def _run_task(self, task_fn: Callable, *args, **kwargs) -> bool:
        success = False
        fail_msg = ""
        self._send_task_started()
        try:
            self._logger.info(f"Executing Task: {self._last_task_name}")
            if task_fn.__name__ in ['setup', 'teardown']:
                task_fn()
            else:
                task_fn(*args, **kwargs)
            self._logger.info(f"Completed Task: {self._last_task_name}")
            success = True
        except Exception as excn:  # pylint: disable=broad-except
            # Catch Base Exception to prevent program from crashing
            # due to any uncaught exception.  This allows the failure to be
            # reported and the teardown routine to run.
            fail_msg = str(excn)  # TODO: Bounce this back to console at the end of teardown for easy access FINBOX-1240
            self._logger.error(f"task {self._last_task_name} failed due to uncaught exception. Exception: {fail_msg}",
                               exc_info=True)

        self._send_task_finished(success, reason=fail_msg)
        self._task_execution_counter += 1

        return success

    def _task_executor_single_operation(self, task: FactoryStandTask) -> bool:
        abort = False
        self._last_task_name = task.name
        if self._stop_requested:
            # self._send_task_started()
            self._logger.warning("Attention! Stop was requested.")
            # self._send_task_finished(False, "Stop was requested")
            abort = True
        else:
            if not self._run_task(task.function, *task.args, **task.kwargs):
                if self.CONTINUE_ON_FAILURE:
                    self._logger.info("CONTINUE_ON_FAILURE logic is True, continuing sequence execution "f"despite of a failure in task {self._last_task_name}")
                else:
                    abort = True
        return abort

    def _single_execution_checker(self, task: FactoryStandTask) -> bool:
        setup_teardown_logic = task.function.__name__ in ("setup", "teardown") and self.get_config_value("enable_loop_on_setup_teardown", False)
        return self._last_task_name.startswith(self.SINGLE_EXECUTION_PREFIX) or setup_teardown_logic

    def _run_tasks_on_duts(self) -> bool:
        abort = False
        for task in self._tasks:
            self._active_sequence_report = None  # clear active report handler before looping through DUTs
            if not abort:
                self._last_task_name = task.name

                if self._single_execution_checker(task):
                    self._logger.info(f"{self._last_task_name} is single operation task, # reports: {self._max_number_of_duts}")
                    abort = self._task_executor_single_operation(task)
                else:
                    gui_sn, abort, fail_msg = self._task_executor_on_multi_dut(task)
                    success = True if abort is False else False
                    self._send_task_finished(success, fail_msg, False)
        return abort

    @property
    def isinstance_multidut(self):
        """Determines if an instance is MultiDutTaskSequence.

        Returns:
            bool: True if instance is MultiDutTaskSequence, False otherwise.
        """
        from kgstand.lib.sequence_multi_dut import MultiDutTaskSequence

        return isinstance(self, MultiDutTaskSequence)

    @property
    def ismultidut(self):
        """Determines if station is a multi-dut setup.

        Returns:
            bool: True if station is a multi-dut setup, False otherwise.
        """
        return self.isinstance_multidut or (self._max_number_of_duts > 1)

    def _task_executor_on_multi_dut(self, task: FactoryStandTask) -> namedtuple:
        BatchStatus = namedtuple("gui_display_sn_picker", ["gui_sn", "abort", "fail_reason"])
        abort = False
        fail_msg = ""
        first_failed_sn, last_failed_sn = "", ""
        for idx, report_handler in enumerate(self._seq_report_handlers):
            report_handler.task_result_creation(self._last_task_name, "Asia/Bangkok")
            self._active_report_handler = report_handler
            self._current_dut_index = self._active_report_handler.report_sn

            if self._stop_requested:
                abort = True  # To stop the outer for loop
                self._logger.info(f"Attention! Stop was requested. Aborting task execution on SN: {self._active_report_handler.report_sn}")
                report_handler.task_result_final_call(False, "Stop was requested")
                break
            try:
                self._logger.info(
                    f"Executing Task: {self._last_task_name} , DUT Index/Total DUTs: "
                    f"{idx + 1}/{len(self._seq_report_handlers)} , DUT SN: {self._active_report_handler.report_sn}"
                )
                if self.ismultidut:
                    task.function(*task.args, **task.kwargs, sn=self.serial_number)
                else:
                    task.function(*task.args, **task.kwargs)
                report_handler.task_result_final_call(True)
                self._logger.info(f"Completed Task {self._last_task_name} , DUT SN : {self._active_report_handler.report_sn}")
            except Exception as excn:  # pylint: disable=broad-except
                last_failed_sn = self._active_report_handler.report_sn
                fail_msg = str(excn)  # TODO: FINBOX-1240 Bounce this back to console at the end of teardown
                self._logger.error(f"task {self._last_task_name} failed due to uncaught exception on DUT SN "
                           f"{last_failed_sn}. Exception: {fail_msg}", exc_info=True)
                report_handler.task_result_final_call(False, fail_msg)
                if self.CONTINUE_ON_FAILURE:
                    if not first_failed_sn:
                        self._logger.debug(f"Capturing the first DUT failure on {self._last_task_name} task "
                                   f"execution to report to protobuf/GUI: {last_failed_sn}")
                        first_failed_sn = last_failed_sn
                    self._logger.info("CONTINUE_ON_FAILURE logic is True, continuing sequence execution despite of "
                              f"a failure in task {self._last_task_name} on DUT SN {last_failed_sn}")
                elif self.CONTINUE_ON_MULTI_DUT_FAILURE:
                    if not first_failed_sn:
                        self._logger.debug(f"Capturing the first DUT failure on {self._last_task_name} task "
                                   f"execution to report to protobuf/GUI: {last_failed_sn}")
                        first_failed_sn = last_failed_sn
                else:
                    abort = True  # To stop the outer for loop
                    break
            self._task_execution_counter += 1
        gui_sn = first_failed_sn if first_failed_sn else (last_failed_sn if last_failed_sn else self._active_report_handler.report_sn)
        return BatchStatus(gui_sn, abort, fail_msg)

    def _run_task_execution(self):
        for report_handler in self._seq_report_handlers:
            report_handler.begin_collecting("Asia/Bangkok")

        self._last_task_name = "setup"
        self._aborting = not self._run_task(self.setup)  # True if task executed without error or exception
        if not self._aborting:
            if not self.ismultidut:
                self._aborting = self._run_tasks_on_duts()
            else:
                # if not self._barcodes_scanned:
                #    self._logger.error("Make sure to call barcode scan API in the setup method for the tasks to be executed.")
                # else:
                self._aborting = self._run_tasks_on_duts()

        self._logger.info(f"Test result aborting: {self._aborting}")

        self._last_task_name = "teardown"
        self._run_task(self.teardown)

        for idx, report_handler in enumerate(self._seq_report_handlers):
            report_handler.sequence_report_final_call(self.all_tasks_executed)

        reporting_results: List[ReportingResult] = [
            ReportingResult(handler=report_handler, status=ReportingStatus.SKIPPED)
            for report_handler in self._seq_report_handlers
        ]

        mes_status = ReportingStatus.SKIPPED
        if self._mes_system:
            mes_status = self._report_to_mes_system(reporting_results)
        self._logger.info(f"Mes upload status: {mes_status}")

        # upload to ftp
        report_path = self._save_report(reporting_results)
        report_status = ReportingStatus.SKIPPED
        upload_report_enable = self.get_config_value("upload_report_enable", False)
        if self._ftp_client_info and upload_report_enable:
            report_status = self._upload_report(str(report_path))
        self._logger.info(f"Report upload status: {report_status}")
        if mes_status == ReportingStatus.FAILED:
            self._aborting = True

        self._send_task_end(abort=self._aborting)
        time.sleep(1)
        self._logger.removeHandler(self._log_hdlr)   # Remove the custom handler
        self._logger.removeHandler(self._file_handler)     # Remove the file handler
        time.sleep(1)
        self._file_handler.close()
        time.sleep(1)
        shutil.rmtree(self._test_report_dir)

    def _save_report(self, reporting_results) -> str:
        try:
            for reporting_res in reporting_results:
                report_handler = reporting_res.handler
                sequence_report = report_handler.report_to_sequence_report()
                report_data = report_handler.report_to_sequence_report().model_dump_json()
                temp_report = json5.loads(report_data) 
                report_data_path = Path("./report.json")
                with open(report_data_path, "w", encoding="utf-8") as file:
                    json.dump(temp_report, file, indent=4)
                formatted_timestamp = sequence_report.summary.start_utc.strftime("%Y%m%d%H%M%S")
                zipfile_name = f"{sequence_report.summary.serial_number}_{sequence_report.summary.part_number}_{formatted_timestamp}"
                report_zip_path = Path(self._test_report_dir) / f"{zipfile_name}.zip"

                with zipfile.ZipFile(report_zip_path, "x", zipfile.ZIP_DEFLATED) as zip_ref:
                    for file in Path(self._test_report_dir).rglob("*"):
                        if file.suffix in {".conf", ".txt", ".json"} and file != report_zip_path:
                            zip_ref.write(file, file.relative_to(self._test_report_dir))
                    zip_ref.write(report_data_path)
                time.sleep(1)
                parent_dir = Path(self._test_report_dir).parent
                final_zipped_path = Path(parent_dir) / f"{zipfile_name}.zip"
                shutil.copy2(report_zip_path, final_zipped_path)
                time.sleep(1)
                os.remove(report_data_path)
                self._logger.info(f"Report attachments zipped to {final_zipped_path}")
        except Exception as e:
            self._logger.error(f"Create report failed. {e}")
            return False
        return str(final_zipped_path)

    def _upload_report(self, file_path: str) -> ReportingStatus:
        try:
            ftp_client = FtpClient(self._ftp_client_info)
            if ftp_client.ping_host():
                status = ftp_client.upload_file_to_ftp(self._ftp_client_info.report_dir, file_path)
                return ReportingStatus.SUCCEEDED if status else ReportingStatus.FAILED
            return ReportingStatus.SKIPPED
        except Exception as e:
            self._logger.error(e)
            return ReportingStatus.FAILED

    def _load_mes(self):
        if self.get_config_value("mes_enable", False) is True:
            mes_config_dict = self.get_config_value("mes_system")
            self._mes_system = load_mes_from_config(mes_config_dict, self._logger)

    def _report_to_mes_system(self, reporting_results: List[ReportingResult]) -> ReportingStatus:
        """Report to MES system will send when mes_enable = true.

        Args:
            reporting_results (List[ReportingResult]): List of reporting results.

        Returns:
            ReportingStatus: Status of upload, one of SUCCEEDED, FAILED, SKIPPED.
        """
        self._logger.info("Beginning report to MES system.")

        mes_dict = self.get_config_value("mes_system")
        first_report_handler = None
        status = ReportingStatus.SUCCEEDED
        for idx, report_result in enumerate(reporting_results):
            if idx == 0:
                first_report_handler = report_result.handler

            report_handler = report_result.handler

            start_time_diff = (
                report_handler.report.summary.start_utc - first_report_handler.report.summary.start_utc
            )
            report_duration = (
                start_time_diff + timedelta(milliseconds=report_handler.report.summary.duration_ms)
            ).total_seconds()
            error_message = ""
            failed_tid = None
            failed_mid = None

            try:
                self._mes_system.mes_report(
                    MESReportData(
                        test_report=TestReport(
                            dut_info=DutInfo(
                                serial=report_handler.report_sn,
                                part=report_handler.report_pn,
                                station=mes_dict.get("program_name", ""),
                                operation=mes_dict.get("operation", ""),
                                operator=mes_dict.get("operator_name", ""),
                            ),
                            start=str(first_report_handler.report.summary.start_local),
                            duration=report_duration,
                            result=report_handler.report_status == "Passed",
                            errmsg=error_message,
                            failed_tid=failed_tid,
                            failed_mid=failed_mid,
                        )
                    ), self.DISABLE_PN_CHECK
                )
                # self.info(f"Got response: {self._multi_mes_report_response[report_handler.report_sn]}")
            except (MESError, MESValidationError) as mes_exc:
                self._logger.error(f"Exception occurred during MES report upload: {mes_exc}", exc_info=True)
                report_handler.add_msg_to_sequence_report("Report upload to MES System failed")
                status = ReportingStatus.FAILED
        return status

    def get_config_value(self, name: str, raise_exception: bool = True) -> Union[None, str, float, int,
                                                                                 bool, dict, list]:
        if name == "overrides":
            raise KeyError('"overrides" is an invalid key name')

        # Check Global config first, its values override task config
        if name in self._global_config:
            return self._global_config[name]

        # Check task configuration
        elif name in self._task_config:
            return self._task_config[name]

        # Check overrides in task config for a default value
        elif name in (overrides := self._task_config.get("overrides", {})):
            return overrides[name]

        elif raise_exception:
            raise KeyError(f"Key {name} is not in any of the config files")

    def get_limit_dict(self, config_key: str) -> dict:
        if self._limit_config:
            return self._limit_config["limits"][config_key]
        else:
            raise ex.TaskExecutionFailure(f"_limit_config data is None and but {config_key} dict value been requested")

    def logger(self) -> Logger:
        return self._logger

    def _obtain_report_data(self):
        summary_data = {
            "version_info": rt_models.FactoryStandVersionInfo(
                python_version=PackageVersion.python_version(),
                framework_version=PackageVersion.factorystand(),
                sequences_version=PackageVersion.factorystand_sequences()
            ),
            "tz_identifier": System.local_timezone().key
        }

        for prop in ("operation", "program_name", "test_fixture_identifier", "operator_name"):
            if (val := self.get_config_value(prop, False)):
                summary_data[prop] = val

        if "test_fixture_identifier" not in summary_data:
            summary_data["test_fixture_identifier"] = System.system_hostname()

        for report_handler in self._seq_report_handlers:
            report_handler.set_summary_fields(**summary_data)

    def request_user_input(
        self,
        prompt: str,
        image_url: str = ""
    ) -> MessageFormat:
        msg = MessageFormat(self._last_task_name, MessageType.USER_INPUT_EVENT, prompt, "", image_url)
        self._send_msg(msg)
        # Wait for user input to be received
        self._user_input_event.wait()
        self._user_input_event.clear()
        return self._last_user_input_msg

    def _scan_barcode_criteria_check(self):
        if (expected_serial_number_len := self.get_config_value("sn_length", False)) is not None:
            BarcodeScannerRegex.serial_number_length = expected_serial_number_len

        if (expected_part_number_len := self.get_config_value("pn_length", False)) is not None:
            BarcodeScannerRegex.part_number_length = expected_part_number_len

        if (sn_regex := self.get_config_value("sn_regex", False)) is not None:
            BarcodeScannerRegex.serial_number_regex = sn_regex

        if (pn_regex := self.get_config_value("pn_regex", False)) is not None:
            BarcodeScannerRegex.part_number_regex = pn_regex

    @property
    def multi_mes_validate_response(self):
        return self._multi_mes_validate_response

    @property
    def part_number_list(self) -> List[str]:
        """Returns list of UUT part numbers.

        Returns:
            List[str]: List of all DUT PNs with active report instance.
        """
        return [report_handler.report_pn for report_handler in self._seq_report_handlers]

    @property
    def serial_number_list(self) -> List[str]:
        """Returns list of UUT serial numbers.

        Returns:
            List[str]: List of all DUT SNs with active report instance.
        """
        return [report_handler.report_sn for report_handler in self._seq_report_handlers]

    @property
    def max_barcode_read_attempts(self):
        """This method sets the max number of barcode scanning attempts.

        Default is self.SCAN_ATTEMPTS, unless override by "max_barcode_scanner_attempts" in config.
        """
        return self.get_config_value("max_barcode_scanner_attempts", raise_exception=False) or self.SCAN_ATTEMPTS

    def register_barcode(self, barcode_strings: list):
        """Registers barcode strings and perform other operations of scan bar code for all DUTs in one call.

        Args:
            barcode_strings (list): List of Barcode strings for each DUT. It may contain skip_barcode_string for
                some of DUTs which are not connected to the slots.
        """
        self.assertTrue(
            barcode_strings is not None and len(barcode_strings) > 0, "Require at least one barcode string to register."
        )
        self._scan_barcode_multi_dut(method=BarcodeScan.CONFIGURATION, barcode_strings=barcode_strings)

    def _scan_barcode_multi_dut(
        self,
        method: BarcodeScan = BarcodeScan.CONSTRUCTOR,
        disable_scan_confirmation: bool = DISABLE_SCAN_CONFIRMATION,
        barcode_strings: list = None,
    ):
        """Scans the barcode for all the available SN/PN pairs for all the DUTs in one call.

        If self._skip_barcode_string specified, removes the not-yet populated sequence object
        report instance from self._seq_report_handlers which would mean lesser number of DUTs for task execution.
        This would mean operator would be able to dynamically assign number of active DUTs for the sequence run.

        Args:
            method (BarcodeScan): Defines the logic on how to retrieve max_number_of_duts and skip_barcode_string
                constructor, configuration file or operator prompts are the supported methods.

            disable_scan_confirmation (bool): Disable Y/N prompts after barcode scan API

            barcode_strings (list): List of Barcode strings for each DUT. It may contain skip_barcode_string for
                some of DUTs which are not connected to the slots.

        Raises:
            AssertionError: For invalid logic and report instance checks
            KeyError: In case of BarcodeScan, method is not BarcodeScan.CONFIGURATION or BarcodeScan.PROMPT_ALL)
                      for json mode.
            ex.TaskExecutionFailure: If no available unassigned report instance is found
            ex.BarcodeScannerParseError: If the scanned barcode does not match with the regex
        """

        self.assertTrue(
            (not self.ismultidut) or self._last_task_name == "setup", "Scan barcode should execute in setup routine."
        )
        self.assertFalse(self._barcodes_scanned, "scan_barcode method has already been called.")
        self.assertTrue(
            self._max_number_of_duts == len(self._seq_report_handlers),
            "There should be same number of report instances that matches "
            "the max_number_of_duts defined in the constructor.",
        )

        original_report_list_size = len(self._seq_report_handlers)
        self._logger.info(
            f"Scan barcode call been made with INITIAL max_number_of_duts: {original_report_list_size} and "
            f"skip_barcode_string: {self._skip_barcode_string} and scan_barcode method: {method}"
        )

        if method == BarcodeScan.CONFIGURATION:
            self._logger.info("Barcode scan arguments retrieval method is through configuration file if specified.")
            for key in ["max_number_of_duts", "skip_barcode_string"]:
                if (tmp := self.get_config_value(key, False)) is not None:
                    self._logger.info(f"Reading {key} as {tmp} from the configuration file.")
                    setattr(self, f"_{key}", tmp)
                else:
                    self._logger.info(f"{key} is not defined using the value in constructor {getattr(self, f'_{key}')}")
        elif method == BarcodeScan.CONSTRUCTOR:
            self._logger.info(
                "Using constructor method in scan_barcode API, configuration file 'skip_barcode_string'"
                "and 'max_number_of_duts' ignored."
            )
            self.assertTrue(self._max_number_of_duts.isnumeric(), "Want numeric value for number of DUTs >=1.")
        self._logger.info(
            f"Scan barcode call been made with FINAL max_number_of_duts: {self._max_number_of_duts} and "
            f"skip_barcode_string: {self._skip_barcode_string}"
        )

        self._max_number_of_duts = int(self._max_number_of_duts)
        self.assertTrue(
            self._max_number_of_duts >= 1,
            f"There should at least be one DUT to be set. " f"Current _max_number_of_duts: {self._max_number_of_duts}",
        )

        report_difference = abs(self._max_number_of_duts - original_report_list_size)
        if self._max_number_of_duts > original_report_list_size:
            self._logger.info(
                f"There is more DUT defined in configuration file ({self._max_number_of_duts}) "
                f"max_number_of_duts in constructor ({original_report_list_size}). Adding "
                f"{report_difference} reports to the self._seq_report_handlers."
            )
            new_handlers = [deepcopy(self._seq_report_handlers[-1]) for _ in range(report_difference)]
            for handler in new_handlers:
                handler.report.report_uuid = uuid.uuid4()
            self._seq_report_handlers.extend(new_handlers)
        elif self._max_number_of_duts < original_report_list_size:
            self._logger.info(
                f"Editing the size of the self._seq_report_handlers from {original_report_list_size} to "
                f"{self._max_number_of_duts} by removing last {report_difference} from the end."
            )
            del self._seq_report_handlers[-report_difference:]

        self.assertTrue(
            self._max_number_of_duts == len(self._seq_report_handlers),
            "There should be same number of report instances that matches "
            "the max_number_of_duts retrieved from the scan_barcode API.",
        )

        for i in range(self._max_number_of_duts):
            self._current_dut_index = str(i)
            barcode_string = barcode_strings[i] if barcode_strings else None
            self._logger.info(
                f"Barcode scan in progress for DUT {i + 1}/{self._max_number_of_duts}, provided barcode: "
                f"{barcode_string}"
            )
            self._scan_barcode(disable_scan_confirmation=disable_scan_confirmation, barcode_string=barcode_string)

        if not self.ismultidut:
            self._active_report_handler = self._seq_report_handlers[0]

    def _scan_barcode(self, disable_scan_confirmation: bool = DISABLE_SCAN_CONFIRMATION, barcode_string: str = None):
        res = None
        initial_sn_set_length = None
        barcode_scan_skipped = False
        scanned = ""

        for i in range(self.max_barcode_read_attempts):
            try:
                self._logger.info("Checking the barcode...")
                initial_sn_set_length = len(self._scanned_sn_set)
                if barcode_string is None:
                    user_input_msg = self.request_user_input(f"Scan UUT No: Attempt: {i + 1}/{self.max_barcode_read_attempts} (SN,PN) Barcode: ")
                    self._logger.info(f"Scan barcode task received: {user_input_msg.message}")
                    if user_input_msg.result == "OK":
                        skip_barcode_string = None
                        scanned = user_input_msg.message
                    else:
                        raise ex.TaskExecutionFailure("Cancel barcode scan")
                else:
                    scanned = barcode_string

                skip_barcode_string = None
                barcode_scan_skipped = False
                if self._skip_barcode_string:
                    skip_barcode_string = self._skip_barcode_string.upper()
                if scanned.upper() == skip_barcode_string:
                    self._logger.info("Empty barcode scan causes the unassigned report instance found to be removed.")
                    if len(self._seq_report_handlers) > 1:
                        # Not remove the last report instance for protobuf message to work and prevent out of index
                        self._empty_scan_counter += 1
                        barcode_scan_skipped = True
                        break
                    raise ex.TaskExecutionFailure(
                        f"The last report instance has been removed using the skip_barcode_string: "
                        f"{skip_barcode_string}, there is no more report left in self._seq_report_handlers"
                    )
                self._logger.debug(f"Scan barcode task received: {scanned}")
                self._scan_barcode_criteria_check()
                res = parse_2d_scanner_input(scanned, self.DISABLE_PN_CHECK)
                self._scanned_sn_set.add(res.serial_number)

                if initial_sn_set_length != len(self._scanned_sn_set):
                    self._logger.info(f"Successful unique barcode scan SN / PN: {res.serial_number} / {res.part_number}")
                    success = False
                    for report_handler in self._seq_report_handlers:
                        # SN field by default been set to 'SN' if not yet populated, checking it against SN regex to set
                        if not re.compile(BarcodeScannerRegex.serial_number_regex).search(report_handler.report_sn):
                            success = True
                            report_handler.report_sn = res.serial_number
                            report_handler.report_pn = res.part_number
                            if self.get_config_value("append_slot_number_to_fixture_id", raise_exception=False):
                                report_handler.set_summary_fields(slot_id=f"{self._current_dut_index}")
                            break
                    if not success:
                        raise ex.TaskExecutionFailure(
                            f"All the SNs associated with reports are valid, can not override"
                            f" any instance to allocate scanned DUT SN {res.serial_number}"
                        )
                    break
                else:
                    self._logger.warning(
                        f"Last scanned SN in attempt {i + 1}/{self.max_barcode_read_attempts} "
                        "SN: {res.serial_number} barcode already been scanned. Scan a new barcode."
                    )
            except ex.BarcodeScannerParseError as exc:
                self._logger.warning(f"{scanned} barcode scan does not match the regex. {str(exc)}")
        if not barcode_scan_skipped:
            self.assertTrue(
                initial_sn_set_length != len(self._scanned_sn_set),
                f"All the last {self.max_barcode_read_attempts} barcode scan attempt failed on SN uniqueness "
                f"or regex checks. \nScanned: {res}\n Already Scanned SNs: {self._scanned_sn_set}",
            )
            self.report_finder(res.serial_number)  # Uniqueness and existence check
            self._logger.info(f"Got Serial Number for UUT No: {len(self._scanned_sn_set)}: {self.serial_number_list}")
            self._logger.info(f"Got Part Number for UUT No: {len(self._scanned_sn_set)}: {self.part_number_list}")
        else:
            self._logger.info(f"Got Barcode Scan Skip Entry for UUT No : {initial_sn_set_length + 1}: {scanned}")

        if (self._empty_scan_counter + len(self._scanned_sn_set)) == self._max_number_of_duts:
            self._logger.info("Series of scan barcode task execution has ended. Last checks are in progress.")
            # self.assertTrue(
            #     self._unassigned_report_finder() is None,
            #     "Barcode scan final call verification failed due to unassigned report instance.",
            # )
            self.assertTrue(
                len(self._seq_report_handlers) == len(self._scanned_sn_set),
                "Number of sequence report instances should match the number of scanned unique SNs",
            )
            self.assertTrue(
                len(self.serial_number_list) == len(self._scanned_sn_set),
                "Serial number property return list should match the number of scanned unique SNs",
            )
            self.assertTrue(
                len(self._scanned_sn_set) > 0, "There should at least be one SN that should have been scanned."
            )
            sn_prop_list, sn_set_list = self.serial_number_list, list(self._scanned_sn_set)
            self.assertTrue(
                sn_prop_list.sort() == sn_set_list.sort(),
                "Serial number property return should match the scanned sn set.",
            )
            for sn in self._scanned_sn_set:
                self.report_finder(sn)

            for idx, report_handler in enumerate(self._seq_report_handlers):
                self._logger.debug(f"Report IDX: {idx + 1} Belongs To: {report_handler.report_sn}")

            self._logger.info(f"Total number of DUTs: {len(self._seq_report_handlers)}")
            self._logger.info(f"The scanned DUTs: {self.serial_number_list}")
            self._barcodes_scanned = True

            if self._mes_system:
                mes_info_dict = self.get_config_value("mes_system")
                for report_handler in self._seq_report_handlers:
                    mes_response = self._mes_system.mes_validate(
                        MESValidationData(
                            dut_info=DutInfo(
                                serial=report_handler.report_sn,
                                part=report_handler.report_pn,
                                station=mes_info_dict.get("program_name", ""),
                                operation=mes_info_dict.get("operation", ""),
                                operator=mes_info_dict.get("operator_name", ""),
                            )
                        ), self.DISABLE_PN_CHECK
                    )
                    self._multi_mes_validate_response[report_handler.report_sn] = mes_response

    def report_finder(self, sn: str) -> SequenceReportHandler:
        report = None
        if not sn:
            raise ex.TaskExecutionFailure(f"Report finder API is called without any SN argument. SN: {sn}.")
        for report_handler in self._seq_report_handlers:
            if report_handler.report_sn.lower() == sn.strip().lower():
                if report:
                    raise ex.TaskExecutionFailure(f"Multiple instance of report object that belongs to same SN {sn}.")
                report = report_handler
        if not report:
            raise ex.TaskExecutionFailure(f"The report instance on {sn} not found within the list of active reports.")
        return report

    def _setup_logging(self):
        """Initialize custom log handler to forward TaskSequence log messages back to the User Interface."""
        self._logger.setLevel(logging.DEBUG)
        self._log_hdlr = TaskLogHandler(self)
        log_fmt = "%(asctime)s %(levelname)s[%(process)d]: %(message)s"
        formatter = logging.Formatter(log_fmt)
        self._log_hdlr.setFormatter(formatter)
        self._logger.addHandler(self._log_hdlr)

        log_file_path = os.path.join(self._test_report_dir, "log.txt")
        self._file_handler = logging.FileHandler(log_file_path)
        self._file_handler.setFormatter(formatter)
        self._logger.addHandler(self._file_handler)

    @property
    def all_tasks_executed(self) -> bool:
        task_count = 1
        if self.ismultidut:
            for task in self._tasks:
                if self._single_execution_checker(task):
                    task_count += 1
                else:
                    task_count += 2
        else:
            task_count = len(self._tasks)
        return self._task_execution_counter >= task_count

    @property
    def stopping(self) -> bool:
        return self._stop_requested

    @staticmethod
    def assertIsNotNone(expr, msg: str = None):  # pylint: disable=invalid-name,no-self-use
        if expr is None:
            errmsg = "AssertIsNotNone expression criteria is None and expected not None."
            if msg is not None:
                errmsg = f"{errmsg} - {msg}"
            raise AssertionError(errmsg)
    
    @staticmethod
    def assertEqual(first: Any, second: Any, msg: str = None):  # pylint: disable=invalid-name,no-self-use
        if not first == second:
            errmsg = f"{first} != {second}"
            if msg is not None:
                errmsg = f"{errmsg} - {msg}"
            raise AssertionError(errmsg)

    @staticmethod
    def assertNotEqual(first: Any, second: Any, msg: str = None):
        if first == second:
            errmsg = f"{first} == {second}"
            if msg is not None:
                errmsg = f"{errmsg} - {msg}"
            raise AssertionError(errmsg)

    @staticmethod
    def assertTrue(expr: bool, msg: str = None):  # pylint: disable=invalid-name,no-self-use
        if not expr:
            errmsg = "AsserTrue expression criteria is False and expected True."
            if msg is not None:
                errmsg = f"{errmsg} - {msg}"
            raise AssertionError(errmsg)

    @staticmethod
    def assertFalse(expr: bool, msg: str = None):  # pylint: disable=invalid-name,no-self-use
        if expr:
            errmsg = "AssertFalse expression criteria is True and expected False."
            if msg is not None:
                errmsg = f"{errmsg} - {msg}"
            raise AssertionError(errmsg)

    @staticmethod
    def equality_check(value: float, compared_value: float, precision: float = 0.001) -> bool:
        return abs(float(value) - float(compared_value)) <= precision

    @MultiDutSN
    def take_measurement(self, meas_arg: TaskMeasurement, name_prefix: str = ""):
        meas = replace(meas_arg)  # shallow copy of input measurement
        string_value_test = False

        try:
            # Input logic check and value assignment that could either be retrieved from numeric/string arg or collector
            if meas_arg.numeric_measurement and meas_arg.string_measurement:
                raise ex.CommonMethodsExecutionError("Both string and float measurements reported, only one allowed.")
            elif (meas_arg.numeric_measurement, meas_arg.string_measurement) == (None, None):
                if not isinstance(meas_arg.collector, Callable):
                    raise ex.CommonMethodsExecutionError("Neither measurement values nor a callable function provided.")

                meas_arg.args = [] if meas_arg.args is None else meas_arg.args
                meas_arg.kwargs = {} if meas_arg.kwargs is None else meas_arg.kwargs

                if not isinstance(meas_arg.args, list):
                    raise AttributeError("Args is provided but not in the expected list type")
                if not isinstance(meas_arg.kwargs, dict):
                    raise AttributeError("Kwargs is provided but not in the expected dictionary type")

                self._logger.info("Measurement using the collector function in progress.")
                value = meas_arg.collector(*meas_arg.args, **meas_arg.kwargs)
            elif isinstance(meas_arg.numeric_measurement, (int, float)):
                value = meas_arg.numeric_measurement
                if isinstance(meas_arg.collector, Callable):
                    raise ex.CommonMethodsExecutionError("Both numeric measurement and collector defined, use only one")
            elif isinstance(meas_arg.string_measurement, str):
                value = meas_arg.string_measurement
                if isinstance(meas_arg.collector, Callable):
                    raise ex.CommonMethodsExecutionError("Both string measurement and collector defined, use only one")
            else:
                raise ex.CommonMethodsExecutionError(
                    "Make sure to provide only one of the following options: \n"
                    "1 - Numeric measurement in either [int, float] type\n"
                    "2 - String measurement in [str] type\n"
                    "3 - Callable Collector function that returns either "
                    "[str, int, float] type"
                )

            # Value assignment is successful, input arguments logic and measurement value type check
            if isinstance(meas_arg.expected_string, str):
                if not isinstance(value, str):
                    raise ex.CommonMethodsExecutionError("Expected string been provided but measurement is not string.")

            if isinstance(value, (int, float)):
                value = float(value)
            elif isinstance(value, str):
                if not meas_arg.comparator.string_compatible_comparator():
                    raise ex.CommonMethodsExecutionError("Str Measurement, comparator is not acceptable for str check.")
                if not isinstance(meas_arg.expected_string, str) and meas_arg.comparator != Comparator.NONE:
                    raise ex.CommonMethodsExecutionError("Expected string argument not been provided for str check.")
                if (meas_arg.lower_limit, meas_arg.upper_limit) != (None, None):
                    raise ex.CommonMethodsExecutionError("Value is in string format but numerical limits been provided")
                string_value_test = True
            else:
                raise ex.CommonMethodsExecutionError(f"Meas API value return {type(value)}, expected [str, int, float]")

            self._logger.info(f"{'String ' if string_value_test else 'Numerical '} Measurement with a measured value: {value}")

            if string_value_test:
                meas.string_measurement = value
            else:
                meas.numeric_measurement = value

            # Special Comparator check and value test type check
            lower_limit, upper_limit = 0.0, 0.0
            if meas_arg.comparator == Comparator.INC:
                if not string_value_test:
                    raise ex.CommonMethodsExecutionError("Include logic can only be used for string measurement.")
                if not isinstance(meas_arg.expected_string, str):
                    raise ex.CommonMethodsExecutionError("String include logic requires expected string to search.")
            elif meas_arg.comparator != Comparator.NONE and not string_value_test:
                lower_limit = float(meas_arg.lower_limit)
                if meas_arg.comparator.upper_limit_in_use():
                    upper_limit = float(meas_arg.upper_limit)

            if not (meas_arg.name and isinstance(meas_arg.name, str)):
                raise ex.CommonMethodsExecutionError(
                    f"Measurement name should be set to non empty string, " f"found {meas_arg.name}"
                )

            meas.name = f"{name_prefix}{meas_arg.name}"

        except (ValueError, TypeError) as excn:
            self._logger.error(f"{meas_arg} causes a ValueError in take_measurement method: {excn}", exc_info=True)
            raise ex.CommonMethodsExecutionError(f"Value error in take measurement method: {excn}") from None

        status_hash = {
            Comparator.NONE: True,
            Comparator.EQ: (
                value == meas_arg.expected_string if string_value_test else self.equality_check(value, lower_limit)
            ),
            Comparator.NE: not (
                value == meas_arg.expected_string if string_value_test else self.equality_check(value, lower_limit)
            ),
            Comparator.GT: (
                False if string_value_test else (value > lower_limit and not self.equality_check(value, lower_limit))
            ),
            Comparator.LT: (
                False if string_value_test else (value < lower_limit and not self.equality_check(value, lower_limit))
            ),
            Comparator.GE: False if string_value_test else (value >= lower_limit),
            Comparator.LE: False if string_value_test else (value <= lower_limit),
            Comparator.GTLT: False if string_value_test else (lower_limit < value < upper_limit),
            Comparator.GELE: False if string_value_test else (lower_limit <= value <= upper_limit),
            Comparator.GELT: False if string_value_test else (lower_limit <= value < upper_limit),
            Comparator.GTLE: False if string_value_test else (lower_limit < value <= upper_limit),
            Comparator.INC: (
                (True if meas_arg.comparator == Comparator.NONE else meas_arg.expected_string in value)
                if string_value_test
                else False
            ),
        }

        meas.status = "Passed" if status_hash[meas_arg.comparator] else "Failed"

        if meas.status == "Failed":
            raise ex.TaskExecutionFailure("Measurement out of boundary condition, pass criteria not been satisfied.")

    def take_measurement_from_config(
        self,
        config_key: str,
        measurement: Union[None, str, float],
        measurement_name: Optional[str] = None,
        collector: Optional[Callable] = None,
        list_args: Optional[list] = None,
        dict_kwargs: Optional[dict] = None,
    ):
        if (
            tmp := self.populate_task_measurement(
                config_key, measurement, measurement_name, collector, list_args, dict_kwargs
            )
        ) is not None:
            self.take_measurement(tmp)

    def populate_task_measurement(
        self,
        config_key: str,
        measurement: Union[None, str, float],
        measurement_name: Optional[str] = None,
        collector: Optional[Callable] = None,
        list_args: Optional[list] = None,
        dict_kwargs: Optional[dict] = None,
    ) -> Union[None, TaskMeasurement]:
        if measurement is None and collector is None:
            raise ValueError("populate_task_measurement call: both the collector and measurement are set to None.")
        meas_limits = self.get_limit_dict(config_key)
        self._logger.debug(f"Retrieved from the limit configuration file {config_key} value: {meas_limits}")
        temp_measurement = None
        if meas_limits.get("disable"):
            self._logger.info(f"Measurement is skipped as disable flag of the {config_key} in limit file been set to True")
        else:
            string_value_test = isinstance(measurement, str)
            temp_measurement = TaskMeasurement(
                name=measurement_name if measurement_name else meas_limits.get("name"),
                comparator=Comparator[meas_limits.get("comparator")],
                numeric_measurement=None if string_value_test else measurement,
                collector=collector,
                args=list_args,
                kwargs=dict_kwargs,
                lower_limit=meas_limits.get("min"),
                upper_limit=meas_limits.get("max"),
                unit=meas_limits.get("unit"),
                string_measurement=measurement if string_value_test else None,
                expected_string=meas_limits.get("expected_string")
            )
            self._logger.debug(f"String Value Test: {string_value_test}, measurement {temp_measurement}")
        return temp_measurement

    def _single_execution_checker_with_task_name(self, sn: Optional[str]) -> bool:
        """Single execution checker using self._last_task_name.
 
        NOTE: This check is for Maintainable API methods and if return is True
            will log the same entry to all reports.
 
        Args:
            sn (Optional[str]): The DUT SN information, if provided bypass the
                check on purpose.
 
        Returns:
            bool: True means single execute
 
        Raises:
            ex.TaskExecutionFailure: Raised if single_execution condition is
                true but sn is provided as if MultiDUT op.
        """
        if not self._last_task_name:
            return False
        has_prefix = self._last_task_name.startswith(self.SINGLE_EXECUTION_PREFIX)
        single_execution = has_prefix or self._last_task_name in ("setup", "teardown")
        if single_execution:
            consider_measurements_results = (
                self.get_config_value("consider_measurements_results", raise_exception=False) is True
            )
            if not consider_measurements_results and sn:
                msg = (
                    f"Single execution logic is True for API call but SN has provided at the same time. SN: {sn} "
                    "Single execution logic do not require and sn as its by definition station specific. "
                    "All the actions and logs in single execution call will be uploaded to all reports. "
                    "Additionally, measurements can be added to reports for specific devices by providing SN and "
                    "setting the config value 'consider_measurements_results' to True."
                )
                self._logger.error(msg)
                raise ex.TaskExecutionFailure(msg)
 
        return single_execution
 
    def _single_execution_checker(self, task: FactoryStandTask) -> bool:
        """Checks if the current task meets the single execution criteria.
 
        Args:
            task (FactoryStandTask): A callable function that represents the task to run
 
        Returns:
            bool: Returns single executor logic status (True means single execute)
        """
        setup_teardown_logic = task.function.__name__ in ("setup", "teardown") and self.get_config_value(
            "enable_loop_on_setup_teardown", False
        )
        return self._last_task_name.startswith(self.SINGLE_EXECUTION_PREFIX) or setup_teardown_logic
 