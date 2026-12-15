import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cerune_paletta import Case, Limits, digest, load_plan, read_json, verify

PLAN = Path(__file__).resolve().parents[1] / "examples" / "plan.json"


class PlanTests(unittest.TestCase):
    def test_duplicate_and_unexpected_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan.json"
            for data in ('{"cases":{},"cases":{}}', '{"cases":{},"args":["--file-root","."]}'):
                plan.write_text(data)
                with self.assertRaises(ValueError):
                    load_plan(plan)
            plan.write_text('{"name":1,"name":2}')
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                read_json(plan)

    def test_cannot_request_paths_imports_or_unreviewed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("../a.ceru", "a.ceru;run", "--file-root", "/a.ceru", "a.ceru\n"):
                with self.assertRaises(ValueError):
                    Case.load(root, "a", {"source":name,"sha256":"0","stdout":""})
            data = b'import "std:process" as process;\n'
            (root / "a.ceru").write_bytes(data)
            spec = {"source":"a.ceru", "stdout":"", "sha256":digest(data)}
            with self.assertRaisesRegex(ValueError, "self-contained"):
                Case.load(root, "a", spec)
            (root / "a.ceru").write_bytes(b"print(1);")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                Case.load(root, "a", spec)

    def test_replay_change_stops_before_invocation(self):
        with patch("cerune_paletta.execute") as run:
            with self.assertRaises(ValueError):
                verify(__file__, load_plan(PLAN)["sum"], replay={"passed":True})
            run.assert_not_called()

    def test_limit_ranges(self):
        for kw in ({"milliseconds":0},{"memory_mib":10},{"output_bytes":True},{"output_bytes":1048577}):
            with self.assertRaises(ValueError):
                Limits(**kw)


@unittest.skipUnless(os.environ.get("CERUNE_BIN"), "set CERUNE_BIN for process checks")
class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.compiler = Path(os.environ["CERUNE_BIN"]).resolve(strict=True)

    def test_privacy_and_stop_site(self):
        case = load_plan(PLAN)["stop"]
        from cerune_paletta.runner import execute

        def fake(results):
            def respond(*args, **kwargs):
                if "stdin" in kwargs:
                    return execute(*args, **kwargs)
                return results.pop(0)
            return respond

        code, start, end = case.stop
        self.assertEqual(case.source[start:end], b"5 / n")
        header = f"cerune: runtime-v1 code={code} node=5 bytes={start}..{end}\n".encode()
        correct = ("exited", 1, case.output, header)
        for err in (header.replace(b"node=5", b"node=7"), header+b"private text\n",
                    header.replace(code.encode(), b"integer-overflow"),
                    header.replace(f"{end}\n".encode(), f"{end+1}\n".encode())):
            wrong = ("exited", 1, case.output, err)
            with patch("cerune_paletta.execute", side_effect=fake([correct]*3+[wrong])):
                result = verify(self.compiler, case)
                self.assertFalse(result["passed"])
                self.assertFalse(result["agreement"])
                self.assertNotIn("private", json.dumps(result))
        with patch("cerune_paletta.execute", side_effect=fake([("exited", 1, b"private", header)]*4)):
            report = verify(self.compiler, case)
            self.assertTrue(report["agreement"])
            self.assertFalse(report["passed"])
            self.assertNotIn("private", json.dumps(report))

    def test_judge_agrees_on_every_route(self):
        from cerune_paletta import _facts, _judge, ROUTES
        case = load_plan(PLAN)["sum"]
        for out, expected in [(b"16\n",[True,True]), (b"wrong",[True,False])]:
            results = {r:("exited",0,out,b"") for r in ROUTES}
            rows, data = _facts(case,results)
            for route in ROUTES:
                self.assertEqual(_judge(self.compiler, rows, data, route), expected)
        declared_stop = Case("stop",case.source,case.output,("none",0,1))
        rows, data = _facts(declared_stop, {r:("exited",0,b"16\n",b"") for r in ROUTES})
        self.assertEqual(_judge(self.compiler, rows, data), [True,False])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            _judge(self.compiler, rows, b"none\n")

    def test_all_routes_and_replay(self):
        for case in load_plan(PLAN).values():
            result = verify(self.compiler, case)
            self.assertTrue(result["passed"], result)
            self.assertEqual(len(result["routes"]), 4)
            self.assertEqual(verify(self.compiler, case, replay=result), result)
            changed = json.loads(json.dumps(result))
            changed["routes"][-1]["exit"] = 99
            with self.assertRaisesRegex(ValueError, "differed"):
                verify(self.compiler, case, replay=changed)

    def test_output_limit_and_exact_size(self):
        case = load_plan(PLAN)["sum"]
        report = verify(self.compiler, case, Limits(output_bytes=3))
        self.assertTrue(report["passed"])
        report = verify(self.compiler, case, Limits(output_bytes=2))
        self.assertEqual(report["routes"][0]["status"], "output-limit")
        self.assertIsNone(report["agreement"])
        self.assertFalse(report["passed"])

    def test_timeout(self):
        case = Case("busy", b"while true { }\n", b"", None)
        report = verify(self.compiler, case, Limits(milliseconds=350))
        self.assertEqual(report["routes"][0]["status"], "timeout")
        self.assertEqual(len(report["routes"]), 1)
