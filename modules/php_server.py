"""Manage a loopback-only PHP development server."""

import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request

from config import PHP_ROUTER, ROOT


class PHPServer:
    def __init__(self):
        self.process = None
        self.port = None

    @property
    def running(self):
        return self.process is not None and self.process.poll() is None

    def start(self, port, progress_callback=None):
        if self.running:
            raise RuntimeError("The local server is already running.")
        executable = shutil.which("php")
        if not executable:
            raise RuntimeError("PHP CLI was not found. Install php-cli and try again.")
        if not isinstance(port, int) or not 1024 <= port <= 65535:
            raise ValueError("Choose a port between 1024 and 65535.")
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError as exc:
                raise RuntimeError("That local port is unavailable.") from exc
        self.process = subprocess.Popen(
            [executable, "-S", "127.0.0.1:{}".format(port), "-t", str(ROOT), str(PHP_ROUTER)],
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.port = port
        for attempt in range(30):
            if progress_callback is not None:
                progress_callback(attempt, 30)
            if self.process.poll() is not None:
                self.process = None
                self.port = None
                raise RuntimeError("PHP exited before the local server became ready.")
            try:
                with urllib.request.urlopen("http://127.0.0.1:{}/health".format(port), timeout=0.4) as response:
                    if response.status == 200:
                        if progress_callback is not None:
                            progress_callback(30, 30)
                        return port
            except (urllib.error.URLError, TimeoutError, OSError):
                time.sleep(0.1)
        self.stop()
        raise RuntimeError("The local server did not become ready in time.")

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        self.process = None
        self.port = None

    def status(self):
        return {"running": self.running, "port": self.port if self.running else None}
