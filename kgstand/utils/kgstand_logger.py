import enum
import logging
import queue
import threading
from collections import namedtuple
from logging import FileHandler, StreamHandler
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
from typing import Any, Optional, Union


class LoggerHandler(enum.Enum):
    """A enum class to define different type of handler that can be used for logging purpose"""

    STREAM = "stream"
    ROTATE = "rotate"
    TIME = "timed"
    FILE = "file"


class LoggerFormat(enum.Enum):
    """An enum class to define different log format to include in logging messages"""

    NAME = " %(name)s"
    LEVEL = " %(levelname)s"
    LINENO = ":%(lineno)d"
    PROCESS = " (P-%(process)d)"
    THREAD = " (T-%(thread)d)"
    TIME = " %(asctime)s"
    FILE = " %(filename)s"
    FUNC = " %(funcname)s"


_name_to_format = {
    "time": LoggerFormat.TIME,
    "name": LoggerFormat.NAME,
    "level": LoggerFormat.LEVEL,
    "process": LoggerFormat.PROCESS,
    "thread": LoggerFormat.THREAD,
    "file": LoggerFormat.FILE,
    "func": LoggerFormat.FUNC,
    "lineno": LoggerFormat.LINENO,
}

_format_order = tuple(_name_to_format.keys())


class LogFilter:
    """
    This class can be used in handlers of logger for filtering logs of diifferent log levels

    Args:
        level (int): log level to filter log message for a handler

    """

    def __init__(self, level):
        self.__level = level

    def filter(self, logRecord):
        """Log the record  as per set log level in log handler"""
        return logRecord.levelno <= self.__level


class FactoryLogger:
    """A generic logger class.

    Can be used at different device drivers and protocols to separately log messages in different files.

    Args:
        name (str): name to create or get logger instance

    """

    def __init__(self, name: str):
        self._logger_name = name
        self._logger = None
        self._format = logging.Formatter(f"{LoggerFormat.TIME}{LoggerFormat.LEVEL}:%(message)s")
        self._level = logging.DEBUG

    def create_logger(self):
        """Initialize the logger with given name.

        If name is not provided then root logger instance is setup and all logs will be streamed to standard output by
        default.
        """
        self._logger = logging.getLogger(self._logger_name)

    def _create_stream_handle(self, *args, **kwargs) -> namedtuple:
        """
        Create the standard logging stream handler for logger instance

        Args:
            args (list): standard positional arguments to stream handler

        Returns:
            ret_handle (namedtuple): Contain handler and message during handler creation

        """
        ret_handle = namedtuple("stream_Handler", "handler message")
        ret_handle.handler = None
        ret_handle.message = ""
        stream = None
        is_handle = True
        if kwargs:
            ret_handle.message = "Keywords arguments given to create handler!!!"
            is_handle = False
        elif not args:
            ret_handle.message = "Message will stream to standard output"
        elif args and len(args) == 1:
            stream = args[0]
            ret_handle.message = "Message will stream to given stream"
        else:
            ret_handle.message = "More than 1 argument given!!!"
            is_handle = False
        if is_handle:
            try:
                if stream:
                    ret_handle.handler = StreamHandler(stream)
                else:
                    ret_handle.handler = StreamHandler()
            except TypeError as e:
                ret_handle.message = str(e)
        return ret_handle

    def _create_rotating_handle(self, *args, **kwargs) -> namedtuple:
        """
        Create the standard logging rotating  handler for logger instance

        Args:
            args (list): standard positional arguments to rotating  handler
            kwargs (dict): standard keyword arguments to rotating handler
        Returns:
            ret_handle (namedtuple): Contain handler and message during handler creation

        """
        ret_handle = namedtuple("rotating_Handler", "handler message")
        ret_handle.handler = None
        ret_handle.message = ""
        try:
            ret_handle.handler = RotatingFileHandler(*args, **kwargs)
        except TypeError as e:
            ret_handle.message = str(e)
        return ret_handle

    def _create_time_rotating_handle(self, *args, **kwargs) -> namedtuple:
        """
        Create the standar timed rotating handler for logger instance

        Args:
            args (list): standard positional arguments to rotating  handler
            kwargs (dict): standard keyword arguments to rotating handler
        Returns:
            ret_handle (namedtuple): Contain handler and message during handler creation

        """
        ret_handle = namedtuple("rotating_Handler", "handler message")
        ret_handle.handler = None
        ret_handle.message = ""
        try:
            ret_handle.handler = TimedRotatingFileHandler(*args, **kwargs)
        except TypeError as e:
            ret_handle.message = str(e)
        return ret_handle

    def _create_file_handle(self, *args, **kwargs) -> namedtuple:
        """
        Create the standard logging file  handler for logger instance

        Args:
            args (list): standard positional arguments to file handler
            kwargs (dict): standard keyword arguments to file  handler
        Returns:
            ret_handle (namedtuple): Contain handler and message during handler creation

        """
        ret_handle = namedtuple("file_Handler", "handler message")
        ret_handle.handler = None
        ret_handle.message = ""

        try:
            ret_handle.handler = FileHandler(*args, **kwargs)
        except TypeError as e:
            ret_handle.message = str(e)
        return ret_handle

    def _create_handler(self, handle_type: LoggerHandler, *args, **kwargs) -> namedtuple:
        """
        Create the logging handler based on handle type for logger instance

        Args:
            handle_type (LoggerHandler): handle type for logging handler creation
            args (list): standard positional arguments for logging handler
            kwargs (dict): standard keyword arguments to logging handler
        Returns:
            res (namedtuple): Contain handler and message during handler creation

        """
        res = None
        if handle_type == LoggerHandler.STREAM:
            res = self._create_stream_handle(*args, **kwargs)
        elif handle_type == LoggerHandler.ROTATE:
            res = self._create_rotating_handle(*args, **kwargs)
        elif handle_type == LoggerHandler.FILE:
            res = self._create_file_handle(*args, **kwargs)
        elif handle_type == LoggerHandler.TIME:
            res = self._create_time_rotating_handle(*args, **kwargs)
        return res

    def info(self, msg: str, *args, **kwargs):
        """Calls standard logging method"""
        if self._logger.getEffectiveLevel() > logging.INFO:
            self.change_logger_level(logging.INFO)
        self._logger.info(msg, *args, **kwargs)

    def error(self, msg: str, *args, **kwargs):
        """Calls standard logging method"""
        if self._logger.getEffectiveLevel() > logging.ERROR:
            self.change_logger_level(logging.ERROR)
        self._logger.error(msg, *args, **kwargs)

    def warning(self, msg: str, *args, **kwargs):
        """Calls standard logging method"""
        if self._logger.getEffectiveLevel() > logging.WARNING:
            self.change_logger_level(logging.WARNING)
        self._logger.warning(msg, *args, **kwargs)

    def debug(self, msg: str, *args, **kwargs):
        """Calls standard logging method"""
        if self._logger.getEffectiveLevel() > logging.DEBUG:
            self.change_logger_level(logging.DEBUG)
        self._logger.debug(msg, *args, **kwargs)

    def create_format(self, *args) -> logging.Formatter:
        """Create the logging format for given arguments"""
        index_list = []
        formatStr = " %(message)s"
        for key in args:
            if key in _name_to_format:
                index_list.append(_format_order.index(key))
        index_list.sort()
        for idx in reversed(index_list):
            formatStr = f"{_name_to_format[_format_order[idx]].value}{formatStr}"
        return logging.Formatter(formatStr)

    def change_handler_setting(self, hndl, format: Optional[logging.Formatter] = None, lvl: Optional[int] = None):
        """
        Change the format and logging level of a given handler

        Args:
            hndl: logging handler
            format (logging.formatter): format for logging record
            lvl (int): logging level to be set
        """
        if not hndl:
            return
        if not isinstance(hndl, (logging.Handler)) or hndl not in self._logger.handlers:
            return
        if format is None and lvl is None:
            return
        if format and isinstance(format, logging.Formatter):
            hndl.setFormatter(format)
        if lvl and isinstance(lvl, int):
            hndl.setLevel(lvl)

    def change_logger_level(self, lvl: Optional[int] = None):
        """
        Change the logging level logger instance

        Args:
            lvl (int): logging level to be set
        """
        if lvl and isinstance(lvl, int):
            self._level = lvl
        self._logger.setLevel(self._level)

    def remove_handler(self, hndl: Union[logging.Handler, list]):
        """
        Remove the given handler from logger instance

        Args:
            hndl (Union[logging.Handler, list]): logging handler
        """
        if not hndl:
            return
        if not isinstance(hndl, (logging.Handler, list)):
            return
        if isinstance(hndl, logging.Handler):
            hdl_list = [hndl]
        else:
            hdl_list = hndl
        for handler in hdl_list:
            if handler and isinstance(handler, logging.Handler) and handler in self._logger.handlers:
                self._logger.removeHandler(handler)
                handler.close()

    def filter_handler(self, hndl, filter_to_add):
        """
        Add a filter class to  given handler for filtering log records

        Args:
            hndl: logging handler
            filter_to_add: a class instance having filter method in it
        """
        if not hndl:
            return
        if (
            not isinstance(hndl, (RotatingFileHandler, StreamHandler, FileHandler, TimedRotatingFileHandler))
            or hndl not in self._logger.handlers
        ):
            return
        hndl.addFilter(filter_to_add)

    def add_handler(self, handler_type: Union[LoggerHandler, logging.Handler], *args, **kwargs) -> namedtuple:
        """Add  a type of handler to logger instance based given arguments

        Args:
            handler_type (Union[LoggerHandler, logging.Handler]): Handler type for handler to create
            args: positional arguments for a handler
            kwargs: keyword arguments for a handler

        Returns:
            res (namedtuple): Handler and message
        """
        res = None
        if not handler_type:
            return res

        if isinstance(handler_type, LoggerHandler):
            res = self._create_handler(handler_type, *args, **kwargs)
        elif isinstance(handler_type, logging.Handler):
            res = namedtuple("Handler", "handler message")
            res.handler = handler_type
            res.message = ""

        if res and res.handler:
            self._logger.addHandler(res.handler)

        return res

    def close(self):
        """Delete logger instance and handlers"""
        for hndl in self._logger.handlers:
            self.remove_handler(hndl)
        del self._logger
        self._logger = None

    def get_logger_level(self):
        """Get the logging level of logger set"""
        return self._logger.getEffectiveLevel()

    def create_handler(
        self,
        handle_type: LoggerHandler = None,
        hndl_args: list = [],
        hndl_kwargs: dict = {},
        formats: Union[str, list] = None,
    ) -> logging.Handler:
        """
        Create a type of handler to logger instance based given arguments

        Args:
            handle_type (LoggerHandler): Handler type for handler to create
            hndl_args (list): list of positional arguments for a handler
            hndl_kwargs (dict): keyword arguments for a handler
            formats (Union[str, list]): log handler format

        Returns:
            res.handler(logging.Handler): handler instance to record log
        """
        res = None
        try:
            res = self.add_handler(handle_type, *hndl_args, **hndl_kwargs)
        except TypeError:
            pass
        if not res:
            return None
        if res:
            formatList = None
            if isinstance(formats, str):
                formatList = [formats]
            if isinstance(formats, list):
                formatList = formats
            if formatList:
                format = self.create_format(*formatList)
                if isinstance(res.handler, logging.Handler):
                    res.handler.setFormatter(format)
        return res.handler

    def get_handlers(self) -> list:
        """
        Returns a list of handlers for the given logger instance.
        """
        return self._logger.handlers


class DeviceLogger:
    """Store the device stdout output in queue and write to logger from a separate thread

    Args:
         logr(FactoryLogger): A logger to log the message store in queue
         timeout(float) : timeout value for queue get for comeout of thread
                          since queue.get() is blocking
    """

    def __init__(self, logr: FactoryLogger, timeout: float = 1):
        self._log = logr
        self._read_timeout = timeout
        self._keep_alive_event = threading.Event()
        self._keep_alive_event.set()
        self._log_queue = queue.Queue(maxsize=0)
        self._log_thread = threading.Thread(target=self._get_data_from_queue)

    def start_log(self):
        """Start the logging thread to log message in logger"""
        self._keep_alive_event.clear()
        self._log_thread.start()

    def _get_data_from_queue(self):
        """Thread function to get data from queue if available

        Raises:
             queue.Empty exception if no data is available in queue,
             every _read_timeout seconds so queue.get() is not blocking
        """
        while not self._keep_alive_event.is_set():
            try:
                log_data = self._log_queue.get(timeout=self._read_timeout)
                self._write_msg_to_log(log_data)
            except queue.Empty:
                pass

    def _write_msg_to_log(self, data: Any, *args, lvl: int = logging.INFO, **kwargs):
        """Check factory logger instance and call the appropriate logging method

        Args:
             data (Any): msg to log in logger
             lvl (int): logging level of message in logger
        """
        msg = None
        if isinstance(data, tuple):
            lvl, msg = data
        if isinstance(data, str):
            msg = data

        if msg is not None and self._log is not None and isinstance(self._log, FactoryLogger):
            if lvl == logging.ERROR:
                self._log.error(msg, *args, **kwargs)
            elif lvl == logging.INFO:
                self._log.info(msg, *args, **kwargs)
            elif lvl == logging.WARNING:
                self._log.warning(msg, *args, **kwargs)
            elif lvl == logging.DEBUG:
                self._log.debug(msg, *args, **kwargs)

    def save_msg_to_queue(self, data: Any):
        """Save any data to queue

        Args:
             data (Any): data to store in queue
        """
        self._log_queue.put(data)

    def stop_log(self):
        """Stop the loging thread"""
        self._keep_alive_event.set()
        if self._log_thread.is_alive():
            self._log_thread.join()


def init_logger(name: str, lvl: Optional[int] = None) -> FactoryLogger:
    """Create a instance of customize logger class object to be used in devices and protocols"""
    factory_logger = None
    if not isinstance(name, str) or name == "":
        return factory_logger
    factory_logger = FactoryLogger(name)
    factory_logger.create_logger()
    factory_logger.change_logger_level(lvl)
    return factory_logger
