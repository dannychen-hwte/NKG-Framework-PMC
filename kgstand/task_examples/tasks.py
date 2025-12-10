# tasks.py

import time

import json5

# from test_data.base import Base
# from test_data.sequence import TaskSequence
# from kgstand.lib.sequence import TaskSequence
from kgstand.lib.sequence import TaskSequence


class TaskManager(TaskSequence):
    def __init__(self, port: int, global_config_path: str):
        super().__init__(port=port, global_config_path=global_config_path)
        print("TaskManager init...")

    def setup(self):
        print("Running setup...")

        # self.connect_to_server_async()
        time.sleep(1)
        dict = {"type": "REPORT_EVENT",
                "task": "setup",
                "message": "2024-11-02 21:41:37,137 INFO[46224]: Running setup."}
        json_string = json5.dumps(dict, indent=4)
        print(json_string)
        # time.sleep(1)
        # self.send_message(json_string)

    def task_list(self) -> list:
        return [self.task_1, self.task_2, self.task_3]

    def task_1(self):
        try:
            print("Executing Task 1")
            dict = {"type": "REPORT_EVENT",
                    "task": "task1",
                    "message": "2024-11-02 21:41:37,137 INFO[46224]: Executing task1."}
            json_string = json5.dumps(dict, indent=4)
            print(json_string)
            # self.send_message(json_string)
            time.sleep(1)
            dict = {"type": "USER_INPUT_EVENT",
                    "task": "task1",
                    "message": "Scan Barcode..."}
            json_string = json5.dumps(dict, indent=4)
        except Exception as e:
            print(e)
        # self.send_message(json_string)
        # while self.waiting_user_input:
        #    time.sleep(1)
        # self.send_message_and_recv(json_string)

    def task_2(self):
        print("Executing Task 2")
        dict = {"type": "REPORT_EVENT",
                "task": "task2",
                "message": "2024-11-02 21:41:37,137 INFO[46224]: Executing task2."}
        json_string = json5.dumps(dict, indent=4)
        # self.send_message(json_string)
        time.sleep(1)

    def task_3(self):
        print("Executing Task 3")
        dict = {"type": "REPORT_EVENT",
                "task": "task3",
                "message": "2024-11-02 21:41:37,137 INFO[46224]: Executing task3."}
        json_string = json5.dumps(dict, indent=4)
        # self.send_message(json_string)
        time.sleep(2)

    def teardown(self):
        print("Running teardown...")
        dict = {"type": "REPORT_EVENT",
                "task": "teardown",
                "message": "2024-11-02 21:41:37,137 INFO[46224]: Running teardown."}
        json_string = json5.dumps(dict, indent=4)
        # time.sleep(1)
        print(json_string)
        # self.send_message(json_string)
        # self.close_connection()


try:
    t = TaskManager(6641, "/opt/calcomp/factorystand/config/global.conf")
except Exception as e:
    print(e)
