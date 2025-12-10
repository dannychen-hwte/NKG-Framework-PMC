"""FTP client class."""
import ftplib
import os
import subprocess
import time
from dataclasses import dataclass
from enum import Enum
from logging import Logger, getLogger
from pathlib import Path

release_folder = "TEST"

logger = getLogger(__name__)

@dataclass
class FtpClientInfo:
    host: str
    username: str
    password: str
    report_dir: str
    timeout: int = 30

class FtpClient:
    def __init__(self, ftp_service: FtpClientInfo):
        self.host = ftp_service.host
        self.username = ftp_service.username
        self.password = ftp_service.password
        self.report_dir = ftp_service.report_dir
        self.timeout = ftp_service.timeout
        self.ftp = None
        self.uploaded_bytes = 0
        self.connection_status = False

    def ping_host(self) -> bool:
        """Ping the FTP server to check connectivity."""
        try:
            logger.info(f"Pinging {self.host}...")
            # '-n 1' for Windows, '-c 1' for Linux/Mac
            command = ["ping", "-n" if os.name == "nt" else "-c", "1", self.host]
            result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if result.returncode == 0:
                logger.info(f"Ping to {self.host} successful.")
                return True
            else:
                logger.error(f"Ping to {self.host} failed. Return code: {result.returncode}")
                return False
        except Exception as e:
            logger.error(f"Error during ping: {e}")
            return False

    def connect(self):
        """Connect to the FTP server."""
        if not self.ping_host():
            logger.error(f"Ping FTP server {self.host} failed. Host is unreachable.")
            self.connection_status = False
            return
        try:
            self.ftp = ftplib.FTP(self.host, timeout=self.timeout)
            self.ftp.login(user=self.username, passwd=self.password)
            self.connection_status = True
            logger.info(f"Connected to FTP server: {self.host}")
        except ftplib.all_errors as e:
            self.connection_status = False
            logger.error(f"Failed to connect to FTP server: {e}")
            raise

    def check_connection_status(self) -> bool:
        """Return the current connection status."""
        return self.connection_status

    def download_file_from_ftp(self, remote_file_path: str, local_file_path: str) -> bool:
        with open(local_file_path, 'wb') as local_file:
            self.ftp.retrbinary(f"RETR {remote_file_path}", local_file.write)
            logger.info(f"Downloaded {remote_file_path} to {local_file_path}")

        self.ftp.quit()
        return True

    def upload_file_to_ftp(self, ftp_target_dir: str, file_path: str) -> bool:
        try:
            filename = os.path.basename(file_path)
            previous_folder = os.path.basename(os.path.dirname(file_path))
            self.connect()
            time.sleep(1)
            self.ensure_directory_exists(f"{ftp_target_dir}/{previous_folder}")
            time.sleep(1)

            file_size = os.path.getsize(file_path)
            uploaded_bytes = 0

            def progress(block):
                nonlocal uploaded_bytes
                uploaded_bytes += len(block)
                logger.info(f"Uploaded { self.uploaded_bytes}/{file_size} bytes")

            with open(file_path, 'rb') as file:
                self.ftp.storbinary(f'STOR {filename}', file, callback=progress)
            logger.info(f"File '{filename}' uploaded successfully.")
            return True

        except OSError as e:
            logger.error(f"OS error: {e}")
        except ftplib.all_errors as e:
            logger.error(f"FTP error: {e}")
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
        self.ftp.quit()
        return False

    def ensure_directory_exists(self, directory_path: str):
        """Ensure the directory exists on the FTP server. Create it if it doesn't."""
        try:
            self.ftp.cwd(directory_path)
        except Exception as e:
            if "550" in str(e):
                self.ftp.mkd(directory_path)
                self.ftp.cwd(directory_path)
            else:
                raise

    def list_folders_with_dir(self, path="./TEST"):
        """List directories using the `dir` method."""
        folders = []

        def parse_line(line):
            # Typically, folders start with 'd' in the permissions column
            if line.startswith("d"):
                parts = line.split(maxsplit=8)  # Split into columns
                if len(parts) >= 9:
                    folders.append(parts[-1])  # Last column is the folder name

        try:
            self.ftp.cwd(path)
            self.ftp.dir(parse_line)  # Call `parse_line` for each line of the output
        except Exception as e:
            logger.error(e)
        return folders
