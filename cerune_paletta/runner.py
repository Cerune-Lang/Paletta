"""One approved, single-file program per fresh working directory."""
from dataclasses import dataclass
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading

ROUTES = {
    "hir": ("run",),
    "mir": ("run-mir",),
    "ssa": ("run-mir", "--ssa"),
    "vm": ("run-vm",),
}


@dataclass(frozen=True)
class Limits:
    milliseconds: int = 5000
    memory_mib: int = 512
    output_bytes: int = 65536

    def __post_init__(self):
        for value, low, high in [(self.milliseconds, 1, 30000), (self.memory_mib, 128, 2048),
                                 (self.output_bytes, 1, 1048576)]:
            if type(value) is not int or not low <= value <= high:
                raise ValueError("invalid execution limit")


def _capture(process, limits):
    streams = [bytearray(), bytearray()]
    lock = threading.Lock()
    failure = []

    def stop(label):
        with lock:
            if failure:
                return
            failure.append(label)
            try:
                if sys.platform == 'linux':
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
            except ProcessLookupError:
                pass

    def drain(pipe, target):
        try:
            while chunk := os.read(pipe.fileno(), 8192):
                with lock:
                    if failure:
                        return
                    if sum(map(len, streams)) + len(chunk) <= limits.output_bytes:
                        target.extend(chunk)
                        continue
                stop("output-limit")
                return
        except OSError:
            stop("read-error")

    readers = [threading.Thread(target=drain, args=(pipe, buf))
               for pipe, buf in zip([process.stdout, process.stderr], streams)]
    for reader in readers:
        reader.start()
    try:
        process.wait(limits.milliseconds / 1000)
    except subprocess.TimeoutExpired:
        stop("timeout")
        process.wait()
    finally:
        if process.poll() is None:
            stop("interrupted")
            process.wait()
        for reader in readers:
            reader.join()
    if failure:
        return failure[0], None, b"", b""
    if process.returncode == 125:
        return "launcher-error", None, b"", b""
    return "exited", process.returncode, bytes(streams[0]), bytes(streams[1])


def execute(compiler, source, route, limits, *, stdin=None):
    if sys.platform not in {"win32", "linux"}:
        raise ValueError("execution requires Windows or Linux")
    with tempfile.TemporaryDirectory(prefix="paletta-") as folder:
        program = Path(folder) / "case.ceru"
        program.write_bytes(source)
        command, *flags = ROUTES[route]
        argv = [sys.executable, "-I", "-S", str(Path(__file__).with_name("_worker.py").resolve()),
                str(limits.memory_mib << 20), str(compiler), command, program.name, *flags,
                "--diagnostic-format", "runtime-v1"]
        env = {"TMP": folder, "TEMP": folder, "TMPDIR": folder, "HOME": folder}
        if sys.platform == "win32":
            env["SystemRoot"] = os.environ["SystemRoot"]
        input_file = subprocess.DEVNULL
        if stdin is not None:
            if len(stdin) > 2 * 1024 * 1024:
                raise ValueError("input exceeds 2 MiB")
            input_file = tempfile.TemporaryFile(dir=folder)
            input_file.write(stdin)
            input_file.seek(0)
        try:
            with subprocess.Popen(argv, cwd=folder, env=env, stdin=input_file,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  start_new_session=sys.platform == "linux",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
                return _capture(process, limits)
        finally:
            if stdin is not None:
                input_file.close()
