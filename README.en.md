# ![Paletta](docs/paletta.svg)

[日本語](README.md) | English

Run a reviewed Cerune example on HIR, MIR, SSA and the VM. Use Python 3.11+ and [Cerune v0.11.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) on Windows x64 or Linux x64.

```sh
python -m pip install .
cerune-paletta list examples/plan.json
cerune-paletta verify examples/plan.json --case stop --compiler /path/to/cerune --record stop.record.json
cerune-paletta replay examples/plan.json --case stop --compiler /path/to/cerune --record stop.record.json
```

Replace `/path/to/cerune` with a trusted compiler. [The stop case](examples/stop.ceru) prints 海 and stops at `5 / n`. A pass requires the expected output, exit status, one diagnostic with the expected reason and UTF-8 byte range, and agreement on the node ID across routes. The CLI exits with 0 on success, 1 on execution mismatch or interruption, and 2 on configuration or replay errors.

## Who decides the result?

Approved plan → four fresh runs → [Cerune verdict program](cerune_paletta/verdict.ceru) → replay record

The host applies OS limits and handles I/O and records. It assigns the same token to identical byte sequences, reserving zero for expected stdout and empty diagnostics in their respective tables. Cerune checks exit codes, output tokens, exact diagnostic agreement including node IDs, reasons and both ends of the expression. Four identical wrong answers fail. Records include the verdict program hash. Tests exercise the judge on all four routes.

## Add a case

Place a UTF-8 file up to 64 KiB next to the [plan](examples/plan.json). Use a lowercase letter followed by lowercase letters, digits, underscores or hyphens before `.ceru`. Review the bytes, calculate their SHA-256 with `sha256sum` or `Get-FileHash`, and register the filename, lowercase hash and exact expected text including newlines. For an expected failure add a code and an expression occurring exactly once.

Start [Luve](https://github.com/Cerune-Lang/Luve) with the same plan and pass `{"name":"stop"}` to `paletta_verify` to read the same verdict through MCP.

## Limits and replay

Every route gets a fresh temporary directory, a copy of the approved source, EOF on stdin, no program arguments and no external connection grants. The first version conservatively rejects the bytes `import` anywhere, including comments and strings. Trust the compiler and registered programs. Run unreviewed programs inside additional OS or VM isolation.

| Option | Default | Per-route limit |
| --- | --- | --- |
| `--timeout-ms` | 5000 | Wall-clock wait |
| `--memory-mib` | 512 | Linux address space or Windows job commit |
| `--output-bytes` | 65536 | Combined stdout and stderr |

Interrupted runs have incomplete comparisons. Allocation failures appear as process exits. A Windows job allows the supervisor and compiler only. A record stores hashes, limits, output lengths, verdicts and stop sites. Replay checks the inputs and compiler against a passing record before running the program again. Keep the original plan and source locally. Review even the hashes before sharing.

Register reviewed single-file examples from [Parallax](https://github.com/Cerune-Lang/Parallax) or [Fracta](https://github.com/Cerune-Lang/Fracta). Use [Cerune project matrix](https://github.com/Cerune-Lang/Cerune/blob/master/docs/design/project-core.en.md) for project tests. Set `CERUNE_BIN` to the absolute compiler path and run `python -m unittest discover -s tests -v` for the full suite.
