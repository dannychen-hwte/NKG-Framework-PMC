"""Utilties for interacting with packages installed on system."""

import hashlib
import json
import logging
import os
import platform
import shutil
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Optional

import pkg_resources
import pkginfo

logger = logging.getLogger(__name__)


def get_package_version(package_name):
    installed_packages = {pkg.key: pkg.version for pkg in pkg_resources.working_set}
    return installed_packages.get(package_name.lower(), "Package not installed")

class PackageVersion:
    """Namespace of functions to grab FactoryStand-related version information from system."""

    @staticmethod
    def python_version() -> str:
        """Python version of this environment."""
        return platform.python_version()

    @staticmethod
    def factorystand() -> Optional[str]:
        """Installed framework version string."""
        return get_package_version("kgstand")

    @staticmethod
    def factorystand_sequences() -> Optional[str]:
        """Installed sequences version string."""
        return get_package_version("kgstand-sequences")

class PackageCheckSum:
    def __init__(self, wheel_path: str = None, metadata_path: str = None):
        self._wheel_path = wheel_path
        self._matadata_path = metadata_path
        self._extract_path = None
        self._set_path()

    def _set_path(self):
        if self._wheel_path:
            self._wheel_path = Path(self._wheel_path)
            self._extract_path = self._wheel_path.with_suffix('')
        if self._matadata_path:
            self._matadata_path = Path(self._matadata_path)

    def _generate_checksum(self, directory):
        """Generate SHA256 checksum for all files in the given directory, excluding the .dist-info folder."""
        sha256_hash = hashlib.sha256()
        for root, dirs, files in os.walk(directory):
            if ".dist-info" in root:
                continue
            if "__pycache__" in root:
                continue
            for file in files:
                file_path = os.path.join(root, file)
                print(file_path)
                with open(file_path, "rb") as f:
                    # Read the file in chunks to avoid memory issues with large files
                    for byte_block in iter(lambda: f.read(4096), b""):
                        sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def do_update_checksum(self):
        self._unzip_wheel(self._wheel_path, self._extract_path)
        time.sleep(1)
        checksum_value = self._generate_checksum(self._extract_path)
        # checksum_value = hashlib.sha256(self._wheel_path.read_bytes()).hexdigest()
        self._write_checksum_to_matadata(self._extract_path, checksum_value)
        time.sleep(1)

        if self._wheel_path.exists():
            self._wheel_path.unlink()
        time.sleep(1)

        self._zip_wheel(self._wheel_path, self._extract_path)
        time.sleep(1)

        # self._get_checksum_from_wheel()

    def _write_checksum_to_matadata(self, directory, checksum_value):
        """Generate SHA256 checksum for all files in the given directory, excluding the .dist-info folder."""
        for root, dirs, files in os.walk(directory):
            if ".dist-info" in root:
                for root, dirs, files in os.walk(root):
                    for file in files:
                        if "METADATA" in file:
                            metadata_path = os.path.join(root, file)
                            with open(metadata_path, 'a') as f:
                                f.write(f"Checksum: {checksum_value}\n")
                            break

    def _unzip_wheel(self, wheel_path, extract_to):
        with zipfile.ZipFile(wheel_path, 'r') as zip_ref:
            zip_ref.extractall(extract_to)
        print(f"Unzipped {wheel_path} to {extract_to}")

    def _zip_wheel(self, wheel_path, extract_dir):
        with zipfile.ZipFile(wheel_path, 'w', zipfile.ZIP_DEFLATED) as zip_ref:
            for file in extract_dir.rglob("*"):
                zip_ref.write(file, file.relative_to(extract_dir))

    def _get_checksum_from_wheel_local(self):
        return self._generate_checksum(self._matadata_path)

    def _get_checksum_from_wheel(self):
        checksum = None
        self._unzip_wheel(self._wheel_path, self._extract_path)
        time.sleep(1)
        for root, dirs, files in os.walk(self._extract_path):
            if ".dist-info" in root:
                for root, dirs, files in os.walk(root):
                    for file in files:
                        if "METADATA" in file:
                            metadata_path = os.path.join(root, file)
                            with open(metadata_path, 'r') as f:
                                for line in f:
                                    if line.startswith('Checksum:'):
                                        checksum = line.split(':', 1)[1].strip()
                                        break
        shutil.rmtree(self._extract_path)
        time.sleep(1)
        os.remove(self._wheel_path)
        time.sleep(1)
        return checksum

    def verify_checksum(self) -> tuple:
        wheel_check_sum = self._get_checksum_from_wheel()
        local_check_sum = self._get_checksum_from_wheel_local()
        return wheel_check_sum, local_check_sum
