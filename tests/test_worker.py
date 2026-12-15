import os
from pathlib import Path
import subprocess
import sys
import unittest

from cerune_paletta import _worker


class WorkerTests(unittest.TestCase):
    def test_limit_is_active_in_child(self):
        if sys.platform == "linux":
            probe = ("import resource; print(resource.getrlimit(resource.RLIMIT_AS)[0],"
                     "resource.getrlimit(resource.RLIMIT_CORE)[0])")
            expected = b"536870912 0"
        elif os.name == "nt":
            probe = """import ctypes as c
k = c.WinDLL('kernel32')
k.GetCurrentProcess.restype = c.c_void_p
flag = c.c_int()
assert k.IsProcessInJob(c.c_void_p(k.GetCurrentProcess()), None, c.byref(flag))
print(flag.value)
"""
            expected = b"1"
        else:
            self.skipTest("No worker on this OS")
        result = subprocess.run(
            [sys.executable, "-I", "-S", str(Path(_worker.__file__).resolve()),
             str(512 << 20), sys.executable, "-I", "-S", "-c", probe],
            capture_output=True, timeout=10, check=True,
        )
        self.assertEqual(result.stdout.strip(), expected)
