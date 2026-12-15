"""Start the compiler only after the OS has accepted the requested limits."""
import os
import subprocess
import sys


def enter_job(limit):
    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [
            ("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", w.DWORD),
            ("min_ws", c.c_size_t), ("max_ws", c.c_size_t), ("processes", w.DWORD),
            ("affinity", c.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD),
        ]

    class Limits(c.Structure):
        _fields_ = [
            ("basic", Basic), ("io", c.c_uint64 * 6),
            ("process_bytes", c.c_size_t), ("job_bytes", c.c_size_t),
            ("process_peak", c.c_size_t), ("job_peak", c.c_size_t),
        ]

    api = c.WinDLL("kernel32", use_last_error=True)
    api.CreateJobObjectW.argtypes = [c.c_void_p, w.LPCWSTR]
    api.CreateJobObjectW.restype = w.HANDLE
    api.GetCurrentProcess.restype = w.HANDLE
    api.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
    api.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    job = api.CreateJobObjectW(None, None)
    info = Limits()
    # Active process count, total committed job memory and kill on last handle close.
    info.basic.flags = 0x8 | 0x200 | 0x2000
    info.basic.processes = 2  # this supervisor and the compiler
    info.job_bytes = limit
    if not (job and api.SetInformationJobObject(job, 9, c.byref(info), c.sizeof(info))
            and api.AssignProcessToJobObject(job, api.GetCurrentProcess())):
        raise c.WinError(c.get_last_error())
    # Keep the non-inheritable handle for the lifetime of this worker.


def main():
    limit = int(sys.argv[1])
    command = sys.argv[2:]
    if sys.platform == "linux":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.execv(command[0], command)
    if sys.platform == "win32":
        enter_job(limit)
        return subprocess.call(command, stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    return 125


if __name__ == "__main__":
    try:
        code = main()
    except (OSError, ValueError, OverflowError):
        code = 125
    sys.exit(code)
