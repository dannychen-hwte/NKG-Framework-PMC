import os
import subprocess


class DebugConsole():
    def __init__(self) -> None:
        super().__init__()
        self.process = None

    def open_console(self):
        self.close_console()
        self.process = subprocess.Popen(
            ["python", "-u", "-c", "import sys; [print(line.strip()) for line in sys.stdin]"],
            stdin=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
            text=True
        )

    def close_console(self):
        if self.process:
            self.process.terminate()
            # self.process.kill()
            self.process = None

    def print(self, message: any):
        print(message)
        try:
            if self.process:
                self.process.stdin.write(str(message) + "\n")
                self.process.stdin.flush()
        except Exception:
            pass


# Example
if __name__ == "__main__":
    debug_console = DebugConsole()
    debug_console.open_console()
    debug_console.print("Open Console!")
    debug_console.print("Logging in new console window.")
    os.system("pause")
    debug_console.close_console()
