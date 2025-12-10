"""FTP client class."""
import ftplib
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from ftplib import FTP
from logging import Logger, getLogger
from pathlib import Path

import pkg_resources
import pkginfo
from packaging.version import Version

from kgstand.utils.ftp_util import FtpClient, FtpClientInfo
from kgstand.utils.package_util import PackageCheckSum, PackageVersion

logger = getLogger(__name__)
class PackageUpdateStatus(Enum):
    NEWVERSIONFOUND = "NEWVERSION"
    FILECHANGE = "FILECHANGE"
    NOUPDATE = "NOUPDATE"
    UPDATEFINISHED = "UPDATEFINISHED"
    UPDATEFAILED = "UPDATEFAILED"
    FTPERROR = "FTPERROR"
    UNEXPECTEDERROR = "UNEXPECTEDERROR"
    PERMISSIONERROR = "PERMISSIONERROR"


class PackageUpdate:
    def __init__(self, ftp_client_info: FtpClientInfo):
        self._package_name = None
        self._package_path = None
        self._ftp_client_info = ftp_client_info
        self._backup_dir = "C:/nkg/factorystand/backup_packages"
        self._target_file = None
        self._ftp_client = None

    def _backup_specific_package(self):
        """Back up a specific package to the specified directory."""
        # Create the backup directory if it doesn't exist
        today = datetime.today().date()
        backup_folder = f"{self._backup_dir}/{today}"
        if not os.path.exists(backup_folder):
            os.makedirs(backup_folder)

        # Find the package's location
        package_location = None
        for pkg in pkg_resources.working_set:
            if pkg.key == self._package_name:
                package_location: str = os.path.join(pkg.location, pkg.key)
                break
        self._package_name = self._package_name.split("-")[-1]
        if package_location and os.path.exists(package_location):
            backup_location = os.path.join(backup_folder, self._package_name)
            os.chmod(package_location, 0o644)
            shutil.copytree(package_location, backup_location, dirs_exist_ok=True)
            time.sleep(1)
            logger.info(f"{self._package_name} has been backed up successfully.")
        else:
            logger.info(f"Package {self._package_name} not found.")

    def _uninstall_package(self):
        """Uninstall the specified package using pip."""
        subprocess.run([sys.executable, "-m", "pip", "uninstall", self._package_name, "-y"])

    def _install_package(self) -> PackageUpdateStatus:
        """Install a package using pip in a Python script."""
        subprocess.run([sys.executable, "-m", "pip", "install", self._package_path])

    def _get_package_info(self) -> str:
        result = subprocess.run(
            [sys.executable, '-m', 'pip', 'show', self._package_name],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        if result.returncode == 0:
            location_line = ""
            for line in result.stdout.splitlines():
                if line.startswith("Location:"):
                    location_line = line.split(":", 1)[1].strip()  # Get the path part after 'Location:'
                    break
        return location_line

    def _remove_wheel_path(self):
        if os.path.exists(self._package_path):
            os.remove(self._package_path)

    def update(self):
        try:
            self._backup_specific_package()
            time.sleep(1)
            self._uninstall_package()
            time.sleep(1)
            self._install_package()
            self._remove_wheel_path()
            return PackageUpdateStatus.UPDATEFINISHED
        except subprocess.CalledProcessError as e:
            return PackageUpdateStatus.UPDATEFAILED
        except PermissionError as e:
            logger.error(e)
            return PackageUpdateStatus.UNEXPECTEDERROR
        except Exception as e:
            logger.error(e)
            return PackageUpdateStatus.UNEXPECTEDERROR

    def _download_package(self):
        target_file = None
        files = self._ftp_client.ftp.nlst(f"{self._ftp_client.report_dir}")
        ftp_sequence_whls = [file for file in files if file.endswith(".whl") and "sequence" in file]

        if len(ftp_sequence_whls) > 0:
            source_file = ftp_sequence_whls[0]
            temp_dir = f"{tempfile.gettempdir()}/nkg"
            os.makedirs(temp_dir, exist_ok=True)
            target_file = f"{temp_dir}/{os.path.basename(ftp_sequence_whls[0])}"
            if self._ftp_client.download_file_from_ftp(source_file, target_file):
                self._target_file = target_file

    def check_update(self) -> PackageUpdateStatus:
        """Check sequence version on ftp and local package, return PackageUpdateStatus."""
        try:
            update_status = PackageUpdateStatus.NOUPDATE
            if self._ftp_client_info is None:
                update_status = PackageUpdateStatus.FTPERROR
            self._ftp_client = FtpClient(self._ftp_client_info)
            self._ftp_client.connect()
            if self._ftp_client.check_connection_status() is False:
                return PackageUpdateStatus.FTPERROR
            self._download_package()
            if self._target_file:
                target_file_info = pkginfo.Wheel(self._target_file)
                ftp_whl_ver = Version(target_file_info.version)
                self._package_name = target_file_info.name
                self._package_path = self._target_file

                if PackageVersion.factorystand_sequences().startswith("Package not installed"):
                    update_status = PackageUpdateStatus.NEWVERSIONFOUND
                local_whl_ver = Version(PackageVersion.factorystand_sequences())
                if ftp_whl_ver > local_whl_ver:
                    update_status = PackageUpdateStatus.NEWVERSIONFOUND

                local_matadata_path = self._get_package_info()
                os.chmod(local_matadata_path, 0o644)
                package_check = PackageCheckSum(self._target_file, f"{local_matadata_path}/kgstand_sequences")
                wheel_check_sum, local_check_sum = package_check.verify_checksum()
                if wheel_check_sum != local_check_sum:
                    update_status = PackageUpdateStatus.FILECHANGE

            return update_status
        except PermissionError as e:
            logger.error(f"A permission error occurred: {e}")
            return PackageUpdateStatus.PERMISSIONERROR
        except ftplib.all_errors as e:
            logger.error(f"A ftp error occurred: {e}")
            return PackageUpdateStatus.FTPERROR
        except Exception as e:
            logger.error(f"An unexpected error occurred: {e}")
            return PackageUpdateStatus.UNEXPECTEDERROR
