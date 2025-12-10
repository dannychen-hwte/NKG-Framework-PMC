import json
import socket
import threading
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Optional


@dataclass
class RequestInput:
    image_url: str


class MessageType(Enum):
    USER_INPUT_EVENT = "USER_INPUT_EVENT"
    REPORT_EVENT = "REPORT_EVENT"
    START_TASK_EVENT = "START_TASK_EVENT"
    FINISH_TASK_EVENT = "FINISH_TASK_EVENT"
    SEQUENCE_FINISH_EVENT = "SEQUENCE_FINISH_EVENT"
    LOG_MESSAGE_EVENT = "LOG_MESSAGE_EVENT"
    STOP_EVENT = "STOP_EVENT"


@dataclass
class MessageFormat:
    task: str
    type: MessageType
    message: str = ""
    result: str = ""
    image_url: Optional[str] = None

    def to_json(self):
        # Convert the dataclass to a dictionary, converting Enum to string
        data_dict = asdict(self)
        data_dict['type'] = self.type.value
        if self.type != MessageType.USER_INPUT_EVENT:
            data_dict.pop('image_url', None)
        return json.dumps(data_dict)


class SocketServer:
    def __init__(self, host='localhost', port=12345):
        self.host = host
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen()
        print(f"Server is listening on {self.host}:{self.port}")
        self.client_socket = None
        self.message_received_callback = None  # Callback function
        self.stop_receiving = False

    def accept_connection(self):
        print("Waiting for a client to connect...")
        self.client_socket, client_address = self.server_socket.accept()
        print(f"Connected to client at {client_address}")

        self.stop_receiving = False
        threading.Thread(target=self._receive_messages_automatically, daemon=True).start()

    def set_message_received_callback(self, callback):
        """Set the callback to be executed when a message is received."""
        self.message_received_callback = callback

    def _receive_messages_automatically(self):
        """ Continuously receive messages from the client in a separate thread """
        while not self.stop_receiving and self.client_socket:
            try:
                message = self.client_socket.recv(1024).decode('utf-8')
                if message:
                    # print(f"Received message from client: {message}")
                    # Trigger the callback if it's set
                    if self.message_received_callback:
                        self.message_received_callback(message)
                else:
                    print("Client disconnected.")
                    self.close_connection()
                    break
            except ConnectionResetError:
                print("Connection was closed by the client.")
                self.close_connection()
                break

    def send_message(self, message: MessageFormat):
        """Send a message to the connected client."""
        if self.client_socket:
            try:
                self.client_socket.sendall(message.to_json().encode("utf-8"))
                # print(f"Sent message to client: {message}")
            except BrokenPipeError:
                print("Failed to send message. Client may have disconnected.")

    def close_connection(self):
        self.stop_receiving = True
        if self.client_socket:
            self.client_socket.close()
            print("Client connection closed.")

    def close_server(self):
        self.stop_receiving = True
        self.server_socket.close()
        print("Server socket closed.")


class SocketClient:
    def __init__(self, host='localhost', port=12345):
        self.host = host
        self.port = port
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.message_received_callback = None  # Optional callback function
        self.stop_receiving = False

        # Connect to the server
        try:
            self.client_socket.connect((self.host, self.port))
            print(f"Connected to server at {self.host}:{self.port}")

            # Start a thread to receive messages
            threading.Thread(target=self._receive_messages_automatically, daemon=True).start()
        except ConnectionRefusedError:
            print("Failed to connect to server.")

    def set_message_received_callback(self, callback):
        """Set the callback to be executed when a message is received."""
        self.message_received_callback = callback

    def _receive_messages_automatically(self):
        """ Continuously receive messages from the server in a separate thread """
        while not self.stop_receiving:
            try:
                message = self.client_socket.recv(1024).decode('utf-8')
                if message:
                    # print(f"Received message from server: {message}")
                    # Trigger the callback if it's set
                    if self.message_received_callback:
                        self.message_received_callback(message)
                else:
                    print("Server disconnected.")
                    self.close_connection()
                    break
            except ConnectionResetError:
                print("Connection was closed by the server.")
                self.close_connection()
                break

    def send_message(self, message: MessageFormat):
        """Send a message to the server."""
        try:
            self.client_socket.sendall((message.to_json() + "\n").encode("utf-8"))
            # print(f"Sent message to server: {message}")
        except BrokenPipeError:
            print("Failed to send message. Server may have disconnected.")

    def close_connection(self):
        """Close the connection to the server."""
        self.stop_receiving = True
        self.client_socket.close()
        print("Client connection closed.")
