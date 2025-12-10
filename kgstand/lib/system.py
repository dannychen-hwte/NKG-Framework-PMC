"""Information about system running kgstand.

Ex. usage:
    from kgstand.lib.system import System
    current_time = System.local_date_time()
    os_info = System.uname_to_str()
"""
# import os
import platform
import socket
from datetime import datetime, timezone
from platform import platform as os_platform

import tzlocal

try:
    # Python 3.9+
    from zoneinfo import ZoneInfo
except ImportError:
    # Python 3.8
    from backports.zoneinfo import ZoneInfo


class System:
    """Collection of staticmethods getting system level info. Class not meant to be instantiated."""

    @staticmethod
    def uname_to_str() -> str:
        """Information about OS."""
        os_info = platform.uname()
        return f"sysname='{os_info.system}', nodename='{os_info.node}', release='{os_info.release}', "\
               "version='{os_info.version}', machine='{os_info.machine}'"

    @staticmethod
    def utc_date_time() -> datetime:
        """Returns current UTC datetime object.

        Returns:
            datetime: Current UTC datetime as an aware datetime object.
        """
        return datetime.now(tz=timezone.utc)

    @staticmethod
    def local_date_time() -> datetime:
        """Returns local datetime object.

        Returns:
            datetime: Current local datetime as a naive datetime object.
        """
        return datetime.now()

    @staticmethod
    def local_timezone() -> ZoneInfo:
        """Returns local timezone information as a ZoneInfo object."""
        return tzlocal.get_localzone()

    @staticmethod
    def today() -> datetime:
        """Returns local datetime object."""
        return datetime.today()

    @staticmethod
    def system_hostname() -> str:
        """Returns hostname of system running kgstand."""
        return socket.gethostname()

    @staticmethod
    def system_os_info() -> str:
        """Returns generic OS information."""
        return os_platform()
