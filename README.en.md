# ![Paletta](docs/paletta.svg)

[日本語](README.md) | English

Run the same Cerune source on HIR, MIR, SSA and VM. Paletta reads the plan, launches the processes, judges results and replays records entirely in Cerune.

```text
plan.json → verify names and hashes → same bytes → HIR ─┐
                                                  MIR ─┤
                                                  SSA ─┤→ compare to expectations → record
                                                  VM ──┘
```

## Prepare a trusted compiler

Use Windows x64 or Linux x64. Build the [development compiler](https://github.com/Cerune-Lang/Cerune/commit/53c8cd7560b5ed6ff84167348603490460b0a0f8) with source pipes and subprocess memory limits. In the Cerune checkout run the following command and put target/release on PATH.

```sh
cargo build --locked --release --bin cerune --example subprocess_linux_supervisor
```

## Inspect the project

```sh
cerune project check --manifest Cerune.toml --allow-read . --sources
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .
cerune project plan paletta --manifest Cerune.toml --route vm
```

The [manifest](Cerune.toml) registers `configure` for setup, `paletta` for verification and four libraries for Luve (`json`, `plan`, `verify`, `evidence`). The [test plan](Cerune.test.toml) checks JSON, addition and division by zero on four routes without launching children.

With v0.11.0, append `--case sum` or `--case stop` to the `project test` command above. [CI](.github/workflows/check.yml) checks the sum, output before division by zero and stop location on all four routes. The JSON code uses `str::slice` from the development compiler.

Review the [file and process permissions](Cerune.permissions.toml) and compare the SHA-256 reported by `project plan` with the value below. After editing permissions, review the requested names before updating the digest.

From the Paletta checkout choose one setup below. Supply trusted absolute paths and a dedicated empty working directory.

```powershell
New-Item -ItemType Directory target/empty
$pin = "eccd3d1efe8a9b1071419836669ee332736cfcd9cd71bb89da04e0c71bc27986"
cerune project run configure --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root target -- windows (Get-Command cerune.exe).Source (Resolve-Path target/empty).Path
```

```sh
mkdir -p target/empty
pin=eccd3d1efe8a9b1071419836669ee332736cfcd9cd71bb89da04e0c71bc27986
cerune project run configure --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root target -- linux "$(command -v cerune)" "$PWD/target/empty" /path/to/target/release/examples/subprocess_linux_supervisor
```

[configure.ceru](src/configure.ceru) creates target/process.json with one registration named compiler. Use the matching Linux supervisor. A failed memory enforcement probe prevents launch. For Linux on Windows use WSL 2.

## Compare four routes

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- list plan.json
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- verify plan.json stop stop.record.json
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- replay plan.json stop stop.record.json
```

[stop.ceru](examples/stop.ceru) prints 海 and a newline (four bytes), then divides by zero at 5 / n. Each route must stop there with that output and the same diagnostic including NodeId. [sum](examples/sum.ceru) expects 16 and a newline.

| JSON field | Meaning |
| --- | --- |
| passed | True only when all four results agree and meet the expectations. Automation must check command success and this field. |
| agreement | Identical output, diagnostics and exit codes across routes. Null for incomplete checks such as a timeout. |
| stop | Matched reason, NodeId and the half-open UTF-8 byte range of the stopping expression. |

Omit the record filename for stdout only. Record creation is exclusive. Replay requires the same plan, source and compiler. The v2 record contains their SHA-256 values, verdicts, output lengths and stop sites. Keep the original text and paths locally. Review hashes before sharing. Use the [previous version](https://github.com/Cerune-Lang/Paletta/tree/323c4ee4f6970394a012ca841813bcfd5ec5b375) for Python v1 records.

## Read CPU and kernel observations

1. Create an empty `target/rom`. Copy the [plan](examples/cisa/plan.json) there and save [Cisa’s cpu.ceru](https://github.com/Cerune-Lang/Cisa/blob/6ee672a9bb2fa57e00bf0363f7479b25648f3a4d/src/cpu.ceru) as `program.ceru` with LF endings.
2. Use the configuration above. The 17-word ROM pops 20 and 10, then computes 12 with nested calls. Paletta checks all nine bytes including line endings on four routes.

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root target/rom --process-config target/process.json -- verify plan.json cisa program.record.json
```

The [evidence library](lib/evidence.ceru) checks saved records offline. `cisa` compares the complete v2 record with the success result for this plan and a compiler SHA-256 supplied by the operator. `boot_iso` checks the machine, entry, arrival and expected ELF SHA-256 in `liseos.entry.json` from the [LiseOS boot test](https://github.com/Cerune-Lang/LiseOS/tree/63922ec2eedc7366c790da0e1c22a2eecc9a049e) and returns the ISO SHA-256.

Confirm the origin of the records using a trusted CI run or a local build. To execute the reviewed Cisa example again, replace `verify` with `replay` above.

## Add a case

1. Put a reviewed UTF-8 file of up to 64 KiB next to the [plan](examples/plan.json). Use a lowercase letter followed by lowercase letters, digits, hyphens or underscores and the .ceru extension.
2. Register the lowercase SHA-256 and expected output including line endings. For expected stops add a reason and an expression occurring exactly once. A plan accepts up to 64 cases.
3. Add each new input and replay filename to `file-read` under `[run.paletta]`. Add only new record names to `file-create`. Review the new digest.
4. [Luve](https://github.com/Cerune-Lang/Luve) can run a named case with paletta_verify using the same plan.

The [runner](lib/verify.ceru) passes reviewed bytes and fixed arguments. Cases have EOF on stdin and no external grants. The first version rejects import even in comments. Each route gets five seconds. Both streams must total at most 64 KiB, with capture limited to 64 KiB per stream. The example caps Windows job commit or Linux per-process address space at 512 MiB. Unreviewed code also requires OS or VM isolation.

Follow [the workflow](.github/workflows/check.yml) to exercise [JSON](tests/json.ceru), [route comparison and replay](tests/verify.ceru) and [wrong results, stop sites and limits](tests/rejections.ceru).
