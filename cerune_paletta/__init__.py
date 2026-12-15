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


def _observation(case, route, result):
    status, exit_code, out, err = result
    matches_output = out == case.output
    stop = None
    if status == "exited":
        if case.stop is None:
            passed = exit_code == 0 and matches_output and not err
        else:
            match = STOP.fullmatch(err)
            if match:
                code, node, start, end = match.groups()
                actual = (code.decode(), int(start), int(end))
                stop = dict(code=actual[0], node=int(node), start=int(start), end=int(end))
            passed = exit_code == 1 and matches_output and stop is not None and actual == case.stop
        status = "matched" if passed else "mismatch"
    return dict(route=route, status=status, exit=exit_code, stdout_bytes=len(out),
                stdout_matches=matches_output if exit_code is not None else None, stop=stop)


def _identity(compiler, case, limits):
    with compiler.open("rb") as stream:
        binary = hashlib.file_digest(stream, "sha256").hexdigest()
    expected = json.dumps([case.output.decode(), case.stop], separators=(",", ":")).encode()
    return dict(schema="paletta-record-v1", case=case.name, platform=sys.platform,
                source_sha256=digest(case.source), compiler_sha256=binary,
                expectation_sha256=digest(expected), limits=asdict(limits))


def verify(compiler, case, limits=Limits(), replay=None):
    """Re-run the named fixture. A record can never select an executable or grant access."""
    compiler = Path(compiler).resolve(strict=True)
    identity = _identity(compiler, case, limits)
    if replay is not None:
        if (not isinstance(replay, dict) or any(replay.get(k) != v for k, v in identity.items())
                or replay.get("passed") is not True):
            raise ValueError("record does not match this approved run")
    rows = []
    reference = None
    agreement = True
    for route in ROUTES:
        result = execute(compiler, case.source, route, limits)
        rows.append(_observation(case, route, result))
        if reference is None:
            reference = result
        elif result != reference:
            agreement = False
        if result[0] != "exited":
            break
    complete = len(rows) == len(ROUTES) and all(row["status"] in ("matched", "mismatch") for row in rows)
    report = dict(identity, routes=rows, agreement=agreement if complete else None,
                  passed=complete and agreement and all(row["status"] == "matched" for row in rows))
    if replay is not None and json.dumps(report, sort_keys=True) != json.dumps(replay, sort_keys=True):
        raise ValueError("replay differed from the saved record")
    return report
