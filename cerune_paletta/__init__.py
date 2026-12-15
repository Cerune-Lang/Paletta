"""Paletta's local, reviewed test plan and replay contract."""
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

from .runner import Limits, ROUTES, execute

NAME = re.compile(r"[a-z][a-z0-9_-]{0,47}")
STOP = re.compile(rb"cerune: runtime-v1 code=([a-z0-9-]{1,64}) node=(\d{1,10}) bytes=(\d{1,10})\.\.(\d{1,10})\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def read_json(path):
    with Path(path).open("rb") as stream:
        data = stream.read(262145)
    if len(data) > 262144:
        raise ValueError("JSON file exceeds 256 KiB")
    return json.loads(data.decode("utf-8"), object_pairs_hook=_object)


@dataclass(frozen=True)
class Case:
    name: str
    source: bytes
    output: bytes
    stop: tuple | None

    @classmethod
    def load(cls, root, name, spec):
        if (not NAME.fullmatch(name) or not isinstance(spec, dict)
                or set(spec) - {"source", "sha256", "stdout", "stop"}
                or not all(isinstance(spec.get(k), str) for k in ("source", "sha256", "stdout"))
                or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}\.ceru", spec["source"])):
            raise ValueError("invalid case or source name")
        root = root.resolve(strict=True)
        path = root / spec["source"]
        if path.is_symlink() or not path.is_file() or path.resolve().parent != root:
            raise ValueError("expected a regular source in the plan directory")
        with path.open("rb") as stream:
            source = stream.read(65537)
        if len(source) > 65536 or digest(source) != spec["sha256"]:
            raise ValueError("review the source size and SHA-256")
        source.decode("utf-8")
        # A deliberately conservative gate until the compiler accepts a closed import set.
        if b"import" in source:
            raise ValueError("only self-contained programs are enabled")
        stop = None
        if "stop" in spec:
            item = spec["stop"]
            if (not isinstance(item, dict) or set(item) != {"code", "expression"}
                    or not isinstance(item["code"], str) or not isinstance(item["expression"], str)
                    or not re.fullmatch(r"[a-z0-9-]{1,64}", item["code"])):
                raise ValueError("invalid stop")
            term = item["expression"].encode()
            start = source.find(term)
            if not term or start < 0 or source.find(term, start+1) >= 0:
                raise ValueError("the stopping expression must occur exactly once")
            stop = (item["code"], start, start + len(term))
        return cls(name, source, spec["stdout"].encode(), stop)


def load_plan(path):
    file = Path(path).resolve(strict=True)
    data = read_json(file)
    if (not isinstance(data, dict) or set(data) != {"schema", "cases"}
            or data["schema"] != "paletta-plan-v1" or not isinstance(data["cases"], dict)
            or not 1 <= len(data["cases"]) <= 64):
        raise ValueError("expected a paletta-plan-v1 plan with 1 to 64 cases")
    return {key: Case.load(file.parent, key, spec) for key, spec in data["cases"].items()}


JUDGE = Path(__file__).with_name("verdict.ceru").read_bytes()


def _facts(case, results):
    # Intern exact byte sequences locally. A collision in Python's hash still
    # requires equality of the original bytes. Send only small integers.
    outputs = {case.output: 0}
    diagnostics = {b"": 0}
    fields = list(case.stop or ("+", "-", "-"))
    rows = []
    for route, (status, exit_code, out, err) in results.items():
        match = STOP.fullmatch(err)
        stop = None
        if match:
            code, node, start, end = match.groups()
            stop = dict(code=code.decode(), node=int(node), start=int(start), end=int(end))
        fields.extend([exit_code, outputs.setdefault(out, len(outputs)),
                       diagnostics.setdefault(err, len(diagnostics))])
        fields.extend((stop["code"], stop["node"], stop["start"], stop["end"])
                      if stop else ("-", "-", "-", "-"))
        rows.append(dict(route=route, status=status, exit=exit_code, stdout_bytes=len(out),
                         stdout_matches=None, stop=stop))
    return rows, "".join(f"{value}\n" for value in fields).encode("ascii")


def _judge(compiler, rows, facts, route="vm"):
    status, code, out, err = execute(compiler, JUDGE, route, Limits(), stdin=facts)
    if status != "exited" or code != 0 or err or not re.fullmatch(rb"(?:true\n|false\n){10}", out):
        raise ValueError("incomplete Cerune verdict")
    flags = [line == b"true" for line in out.splitlines()]
    for index, row in enumerate(rows):
        row["stdout_matches"] = flags[2 * index]
        row["status"] = "matched" if flags[2 * index + 1] else "mismatch"
    return flags[-2:]


def _identity(compiler, case, limits):
    with compiler.open("rb") as stream:
        binary = hashlib.file_digest(stream, "sha256").hexdigest()
    expected = json.dumps([case.output.decode(), case.stop], separators=(",", ":")).encode()
    return dict(schema="paletta-record-v1", case=case.name, platform=sys.platform,
                judge_sha256=digest(JUDGE), source_sha256=digest(case.source), compiler_sha256=binary,
                expectation_sha256=digest(expected), limits=asdict(limits))


def verify(compiler, case, limits=Limits(), replay=None):
    """Re-run the named fixture. A record can never select an executable or grant access."""
    compiler = Path(compiler).resolve(strict=True)
    identity = _identity(compiler, case, limits)
    if replay is not None:
        if (not isinstance(replay, dict) or any(replay.get(k) != v for k, v in identity.items())
                or replay.get("passed") is not True):
            raise ValueError("record does not match this approved run")
    results = {}
    for route in ROUTES:
        results[route] = execute(compiler, case.source, route, limits)
        if results[route][0] != "exited":
            break
    rows, facts = _facts(case, results)
    agreement, passed = None, False
    if len(rows) == 4 and all(row["status"] == "exited" for row in rows):
        agreement, passed = _judge(compiler, rows, facts)
    report = dict(identity, routes=rows, agreement=agreement, passed=passed)
    if replay is not None and json.dumps(report, sort_keys=True) != json.dumps(replay, sort_keys=True):
        raise ValueError("replay differed from the saved record")
    return report
