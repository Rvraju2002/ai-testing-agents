"""Starts the demo app if it is not already running, and stops it only if we started it."""

from __future__ import annotations

import logging
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

logger = logging.getLogger("orchestrator.app")
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "apps/demo-app/backend"


def is_healthy(app_url: str, timeout: float = 2.0) -> bool:
    try:
        return httpx.get(f"{app_url}/api/health", timeout=timeout).status_code == 200
    except httpx.HTTPError:
        return False


class AppManager:
    def __init__(self, app_url: str, startup_timeout: float = 30.0) -> None:
        self.app_url = app_url.rstrip("/")
        self.startup_timeout = startup_timeout
        self.process: subprocess.Popen[bytes] | None = None
        self.reused = False

    def __enter__(self) -> AppManager:
        if is_healthy(self.app_url):
            logger.info("Demo app already running at %s; reusing it", self.app_url)
            self.reused = True
            return self
        parsed = urlparse(self.app_url)
        cmd = [sys.executable, "-m", "uvicorn", "--app-dir", str(BACKEND_DIR), "app.main:app",
               "--host", parsed.hostname or "127.0.0.1", "--port", str(parsed.port or 8000)]
        logger.info("Starting demo app: %s", " ".join(cmd))
        self.process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        deadline = time.monotonic() + self.startup_timeout
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                err = self.process.stderr.read().decode() if self.process.stderr else ""
                raise RuntimeError(f"Demo app exited during startup: {err[-500:]}")
            if is_healthy(self.app_url):
                return self
            time.sleep(0.5)
        self.__exit__(None, None, None)
        raise RuntimeError(f"Demo app not healthy after {self.startup_timeout}s")

    def __exit__(self, *_exc: object) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None
