"""Resource-restricted Docker execution."""

import subprocess
import time
import uuid

from dataclasses import dataclass

@dataclass(frozen=True)
class ExecutionResult:
    returncode: int
    stdout: str
    stderr: str
    elapsed_seconds: float
    timed_out: bool

    @property
    def passed(self):
        return self.returncode == 0 and not self.timed_out

class DockerSandbox:

    def __init__(self, timeout_seconds=30):
        self.timeout_seconds = timeout_seconds

    def run_python(self, source):
        if not isinstance(source, str):
            raise TypeError("Expected Python source.")

        if len(source) > 100000:
            raise ValueError("Execution payload too large.")

        name = "axiom-" + uuid.uuid4().hex

        command = [
            "docker", "run",
            "--rm",
            "--name", name,
            "--pull", "never",
            "--network", "none",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--memory", "256m",
            "--memory-swap", "256m",
            "--cpus", "0.5",
            "--pids-limit", "32",
            "--user", "65534:65534",
            "--log-driver", "none",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=16m",
            "-i",
            "python:3.12-alpine",
            "python", "-I", "-S", "-B", "-",
        ]

        started = time.perf_counter()

        try:
            result = subprocess.run(
                command,
                input=source,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
                check=False,
            )

            return ExecutionResult(
                returncode=result.returncode,
                stdout=result.stdout[-16000:],
                stderr=result.stderr[-16000:],
                elapsed_seconds=time.perf_counter() - started,
                timed_out=False,
            )

        except subprocess.TimeoutExpired:
            try:
                subprocess.run(
                    ["docker", "rm", "-f", name],
                    capture_output=True,
                    timeout=15,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass

            return ExecutionResult(
                returncode=-1,
                stdout="",
                stderr="Execution timed out.",
                elapsed_seconds=time.perf_counter() - started,
                timed_out=True,
            )
