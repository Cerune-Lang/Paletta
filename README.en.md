# ![Paletta](docs/paletta.svg)

[日本語](README.md) | English

Run the same Cerune source on HIR, MIR, SSA and VM. Paletta reads the plan, launches the processes, judges results and replays records entirely in Cerune.

| Case setting | Routes | Examples |
| --- | --- | --- |
| Omitted or `"images": false` | HIR, MIR, SSA and VM | [Division by zero](examples/stop.ceru), [bytes remaining in a packet](examples/numeric/program.ceru), [callback selection](examples/callbacks/program.ceru), [recovery from division by zero](examples/runtime/program.ceru) |
| `"images": true` | Those four plus saved IR and saved VM | [Sum](examples/sum.ceru), [out-of-range index](examples/array.ceru), [row copy](examples/matrix.ceru), [packet receipt (development build)](examples/receipt/program.ceru), [replaying recovery (development build)](examples/runtime/plan.json) |

[Compare Native and WAT exports](docs/exports.en.md) to spot changes in parameter order, types, results and declaration locations in two reports generated from the same source.

[Compare constant evaluation counts](docs/constant-evaluations.en.md) to find the first constant whose initializer took different numbers of instructions in the saved IR and VM reports.

## Prepare a trusted compiler

Extract the Windows x64 or Linux x64 `cerune-kit` from [Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) and put the directory containing `cerune` on PATH.

## Inspect the project

```sh
cerune project check --manifest Cerune.toml --allow-read . --sources
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .
cerune project plan paletta --manifest Cerune.toml --route vm
```

The [manifest](Cerune.toml) registers `configure` for setup, `paletta` for verification and libraries for other applications ([`json`](docs/json.en.md), [`exports`](docs/exports.en.md), [`constant-evaluations`](docs/constant-evaluations.en.md), `cisa`, `plan`, `verify`, `evidence`). The [test plan](Cerune.test.toml) exercises each example on four routes without child process permissions.

The [JSON guide](docs/json.en.md) shows how to convert settings into typed values and read long arrays one item at a time.

Append `--case configure-linux` or `--case configure-windows` to the `project test` command to try creating a configuration without an output directory. Each route must report `unconfigured` at line 6, column 5 of `std:fs` before writing `process.json`, with empty stdout. The `--case configure-usage` example omits the Linux supervisor path and checks that the program prints usage and exits normally.

[CI](.github/workflows/check.yml) compares the sum, output before division by zero and stop location across four routes. On v0.11.0, append `--case sum` or `--case stop` to `project test` above to run these two examples.

Review the [file and process permissions](Cerune.permissions.toml) and compare the SHA-256 reported by `project plan` with the value below. After editing permissions, review the requested names before updating the digest.

From the Paletta checkout choose one setup below. Supply trusted absolute paths and a dedicated empty working directory.

```powershell
New-Item -ItemType Directory target/empty
$pin = "b72d5af0dc002244b0ccc4669ecf070c690d8fe90e9cd2b3a8287b89b9879c40"
cerune project run configure --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root target -- windows (Get-Command cerune.exe).Source (Resolve-Path target/empty).Path
```

```sh
mkdir -p target/empty
pin=b72d5af0dc002244b0ccc4669ecf070c690d8fe90e9cd2b3a8287b89b9879c40
cerune project run configure --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root target -- linux "$(command -v cerune)" "$PWD/target/empty" "$(dirname "$(command -v cerune)")/process-runtime/bin/cerune-process-supervisor"
```

[configure.ceru](src/configure.ceru) creates target/process.json with one registration named compiler. Use the matching Linux supervisor. A failed memory enforcement probe prevents launch. For Linux on Windows use WSL 2.

## Compare results

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- list plan.json
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- verify plan.json array array.record.json
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- replay plan.json array array.record.json
```

Even `list` asks the registered compiler for SHA-256 digests. For `compiler-digest-failed`, check `--process-config` and the `compiler` target first. The codes `plan-digest-failed` and `source-digest-failed` identify which file the compiler could not hash. For `invalid-plan`, check the plan format and whether the source matches its recorded digest.

Library callers can inspect the result of [`plan::load_checked`](lib/plan.ceru) for the same reasons. The existing `plan::load` returns an empty plan on failure.

[array.ceru](examples/array.ceru) prints `["青空"]` and a newline, then stops at `a[1]`. All six routes must agree on those 11 bytes, the reason, the expression span and NodeId.

The [matrix example](examples/matrix.ceru) copies a seating chart and changes the second seat in the original from 2 to 8. In the verify and replay commands above, replace array with matrix and array.record.json with matrix.record.json. All six routes must print the changed row followed by the saved one.

```text
[[1, 8, 3]]
[[1, 2, 3]]
```

Setting `"images": true` in the [plan](examples/plan.json) limits the source to 16 KiB. Paletta asks the registered compiler to build each image, checks the result and pipes the bytes to the same compiler. Each image includes the source, has a [default limit of 128 KiB](#choose-the-ir-and-vm-image-size-limit) and is rebuilt on replay. If a build fails, the row reports `"stage":"build"` and the record has `"agreement":null`. The image and compiler messages stay out of the record.

[stop.ceru](examples/stop.ceru) prints 海 and a newline (four bytes), then divides by zero at 5 / n. Each route must stop there with that output and the same diagnostic including NodeId. [sum](examples/sum.ceru) expects 16 and a newline.

In the [callback example](examples/callbacks/program.ceru), both the hourly and daily calculations print `total` before dividing by zero. The two cases in the [plan](examples/callbacks/plan.json) run the same program and differ only in where they expect it to stop.

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/callbacks --process-config target/process.json -- verify plan.json selected
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/callbacks --process-config target/process.json -- verify plan.json other-site
```

The program chooses the hourly calculation. Every route stops at `total / hours`, so both cases report `agreement` as true. The `selected` case passes. The `other-site` case expects `total / days` and reports `passed` as false. Cerune v0.12.0 checks four routes. With a development build that includes [Cerune #754](https://github.com/Cerune-Lang/Cerune/pull/754), add `"images": true` to both cases in a copy of the plan to check saved IR and VM too.

| JSON field | Meaning |
| --- | --- |
| passed | True only when all selected routes agree and meet the expectations. Automation must check command success and this field. |
| agreement | Identical output, diagnostics and exit codes across routes. Null for incomplete checks such as a timeout. |
| stop | Matched reason, NodeId and the half-open UTF-8 byte range of the stopping expression. |

Omit the record filename for stdout only. Record creation is exclusive. Replay requires the same plan, source and compiler. The v2 record contains their SHA-256 values, verdicts, output lengths and stop sites. Keep the original text and paths locally. Review hashes before sharing. Use the [previous version](https://github.com/Cerune-Lang/Paletta/tree/323c4ee4f6970394a012ca841813bcfd5ec5b375) for Python v1 records.

### Use numeric standard modules

Use Cerune v0.12.0 to check how many bytes are still missing from an eight-byte packet. The [plan](examples/numeric/plan.json) sets `"numeric_imports": true` on the `numeric` case under `cases` and omits `images` to run four routes with the release compiler.

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/numeric --process-config target/process.json -- verify plan.json numeric
```

The [example](examples/numeric/program.ceru) calls `num::parse_u64` to read the number of bytes received. It prints the number still missing, `3` for `"005"` and `0` for `"8"`. The letter in `"5x"` gives `invalid`, while `"9"` exceeds the packet size and gives `too many`. When all four routes match the four expected lines, `passed` is `true`.

With `numeric_imports` set to `true`, the source may begin with either or both declarations below. Keep the aliases and spacing exactly as shown. Use each declaration at most once, in either order. Put one declaration per line with LF or CRLF line endings.

| Declaration | Use |
| --- | --- |
| `import "std:num" as num;` | Parse integers from strings with Cerune v0.12.0 |
| `import "std:num::format" as fmt;` | Format integers as strings with a development build that includes [Cerune #753](https://github.com/Cerune-Lang/Cerune/pull/753). `fmt::hex_u64(255u64)` returns `"ff"` |

Any occurrence of `import` after these declarations results in `invalid-plan`, even in a comment or a string. When both `numeric_imports` and `runtime_imports` are absent or `false`, Paletta checks the entire source for `import`.

If the compiler registered in `target/process.json` can build IR and VM images from standard input containing `import`, add `"images": true` to `numeric` to check the same four lines on six routes. With v0.12.0, this produces `build-failed` on `saved-ir`. Even if the first four routes match, the overall result has `passed` set to `false` and `agreement` set to `null`.

### Continue after division by zero

The [hourly rate example](examples/runtime/program.ceru) divides 120 by 2, 0 and 3 in turn. `rt::attempt` returns the reason for the failed division, so the program reaches the final calculation. The [plan](examples/runtime/plan.json) lists three lines in `stdout` (`60`, `division-by-zero` and `40`) and omits `stop`. Each route records `exit` as `0` and `stop` as `null`.

Use `recover` with Cerune v0.12.0 to compare four routes.

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/runtime --process-config target/process.json -- verify plan.json recover
```

Register a development build of Cerune that supports IR 71 and VM 64 as `compiler` to compare six routes with `recover-images`. End the command above with `verify plan.json recover-images program.record.json` to save a record. Then use `replay plan.json recover-images program.record.json` to repeat the check.

With `"runtime_imports": true`, the first line may contain `import "std:runtime" as rt;` exactly once. Keep the spelling and spacing shown here and use LF or CRLF. Paletta returns `invalid-plan` if both `numeric_imports` and `runtime_imports` are `true` or if `import` appears again, even in a comment or string. For example, adding `import "std:fs" as fs;` on line 2 stops the check when Paletta reads the plan.

### Choose the IR and VM image size limit

Only cases with `"images": true` accept the optional `image_bytes` setting. Use an integer from 1 to 1048576. The default is 131072 bytes. The limit applies to each image, including its source, so choose a value large enough for the larger of the IR and VM images.

The [packet receipt example](examples/receipt/program.ceru) uses a `const fn` to calculate the remaining bytes and `std:num::format` to display the packet ID in hexadecimal. With a development build containing [Cerune #752](https://github.com/Cerune-Lang/Cerune/pull/752) and [#753](https://github.com/Cerune-Lang/Cerune/pull/753), we measured 524,916 bytes for IR and 553,313 for VM. The `receipt` case in the [plan](examples/receipt/plan.json) sets `"image_bytes": 600000`. For larger images, the operator must also raise the limit with `--image-bytes` when running `configure`. The option takes the same range and default as `image_bytes`.

1. Create a new directory named `target/receipt`. In the `configure` command for your platform above, use `--file-root target/receipt` and register the absolute path to the development compiler. Append `--image-bytes 600000` at the end, after the supervisor path on Linux.
2. Select the new `target/receipt/process.json` with the command below.

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/receipt --process-config target/receipt/process.json -- verify plan.json receipt
```

The program should print the three lines below. The final `true` means the runtime result matches the constant. `verify` returns the verdict for all six routes as JSON.

```text
packet=0x1af0 received=5 missing=3
packet=0x1af0 received=8 missing=0
true
```

### Find the cause of a failed check

When `passed` is `false`, check `status` in each row of `routes`. A `timeout` means the child exceeded the time limit. An `output-limit` means it produced too much output. Either condition ends the check at that route with `agreement` set to `null`.

A `mismatch` means the result differs from the plan. Only rows with different stdout include `stdout_diff`. For example, if the plan for [division by zero](examples/stop.ceru) expects `"海\r\n"` and the program prints `"海\n"`, the output fields look like this.

```json
{
  "stdout_bytes": 4,
  "stdout_diff": {"expected_bytes": 5, "offset": 3, "line_endings_only": true},
  "stdout_matches": false
}
```

`offset` counts UTF-8 bytes from zero to the first difference. Here the three bytes of 海 match and the newline differs. If one output ends first, the offset equals the shorter length. A value of `true` for `line_endings_only` means the entire outputs match after converting CRLF to LF on both sides. Paletta judges the original bytes, so check the line endings in the plan and the program. The record adds only the expected length, offset and verdict.

### Find the first differing line in saved output

[compare-output](src/compare_output.ceru) compares saved text without rerunning the original program. Send two JSON strings on separate lines of stdin, expected output first and actual output second. These shell and PowerShell examples both compare LF and CRLF after 海.

```sh
printf '%s\n' '"海\n"' '"海\r\n"' | cerune project run compare-output --manifest Cerune.toml --allow-read . --route vm
```

```powershell
'"\u6d77\n"', '"\u6d77\r\n"' | cerune project run compare-output --manifest Cerune.toml --allow-read . --route vm
```

```text
Different{offset: 3, line: 1, byte_in_line: 4, expected_bytes: 4, actual_bytes: 5, line_endings_only: true}
```

`offset` starts at 0. Both `line` and `byte_in_line` start at 1, and LF starts the next line. The three UTF-8 bytes of 海 match, so the first difference is byte 4 of line 1. Use `"海\n"` for both inputs to get `Matched{bytes: 4}`. The v2 JSON record format and `replay` stay unchanged.

Each input line allows 16,384 bytes including its line ending. Longer lines trigger Cerune’s `limit-exceeded` input error. Missing lines produce `missing-expected` or `missing-actual`, invalid JSON strings produce `invalid-expected` or `invalid-actual`, and an extra line produces `extra-input`. The result shows only the verdict and numbers. Use local test data suitable for sharing.

### Replay the same record with a saved copy of Paletta

Use `examples/array.record.json` created by running `verify` above with Cerune v0.12.0. Keep the compiler registered in `target/process.json` unchanged. For the two commands below, use [Cerune development build 616d271e](https://github.com/Cerune-Lang/Cerune/blob/616d271e6adab632412e37d788bf3c993a7f9e1f/docs/design/owned-routes.en.md#run-a-child-process-from-a-saved-application). The same six routes still check the array example. Here you save and run Paletta itself as IR.

```sh
cerune project build ir paletta --manifest Cerune.toml --allow-read . --include-sources -o target/paletta.ir.json
cerune run-image ir target/paletta.ir.json --manifest Cerune.toml --target paletta --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- replay plan.json array array.record.json
```

`replay` starts the registered compiler again. On success, the JSON output matches the original record with both `passed` and `agreement` set to `true`. To try a saved VM program, replace `ir` with `vm` in both commands, including the filename, which becomes `target/paletta.vm.json`.

## Read CPU and kernel observations

### Find the first difference between instruction traces

Run the [built-in Cisa ROM](https://github.com/Cerune-Lang/Cisa/tree/386a2fa9e1fdfa638583cf1a38c99ce4e0eda6c7) on HIR and VM. Put Cisa and Paletta in the same parent directory. Run these commands from Paletta to see `Identical{steps: 17}`. A single empty line separates the two traces.

```sh
(
    set -e
    cd ../Cisa
    cerune project run cpu --manifest Cerune.toml --allow-read . --route hir -- --trace
    printf '\n'
    cerune project run cpu --manifest Cerune.toml --allow-read . --route vm -- --trace
) | cerune project run trace-cisa --manifest Cerune.toml --allow-read . --route vm
```

The [test case](Cerune.test.toml) changes only r7 after `HALT`. The first two lines contain the value printed by `OUT` and its instruction record.

```text
Different{step: 2, line: 3, offset: 188, field: "r7"}
```

- `step` counts executed instructions and `line` counts lines of the reference, both starting at 1. An `OUT` value belongs to the instruction on the next line. Trailing stop messages use `step: 0`. The byte `offset` starts at 0 and includes line endings.
- The [comparison function](lib/cisa.ceru) takes two arrays of strings, one string per line including its ending. It reports only the position and field of the first difference in the reference. Each trace allows up to 202 lines of up to 256 bytes each, including line endings.
- Paletta recognizes instruction rows by the prefix `{pc: ` (including the trailing space). If only one row is an instruction, for example after a duplicated `OUT` value, it reports `field: "line-kind"`. Use [Cisa's tests](https://github.com/Cerune-Lang/Cisa/blob/386a2fa9e1fdfa638583cf1a38c99ce4e0eda6c7/scripts/check_cpu.py) to validate instruction order and output.
- `Different` and `Rejected` also exit successfully. In automation, check the exit code and require stdout to match `Identical` with the expected instruction count. This means both traces contain instructions and match byte for byte.

### Verify an earlier single-file CPU run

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

The [runner](lib/verify.ceru) passes reviewed bytes and fixed arguments. All cases, including those using numeric modules or `std:runtime`, start with EOF on stdin and no external permissions.

Each child process gets five seconds. During program execution the two streams must total at most 64 KiB, with capture limited to 64 KiB per stream. These limits stay the same when you increase `image_bytes`. Each image build captures up to the `image_bytes` limit on stdout (128 KiB by default) and up to 4 KiB on stderr.

If you have an older `process.json`, run `configure` in an empty directory to create a new one. The example caps Windows job commit or Linux per-process address space at 512 MiB. Unreviewed code also requires OS or VM isolation.

### Reading a timeout

A route with `status` set to `timeout` includes `progress` from the [child process report](lib/verify.ceru). A `stage` of `build` identifies an IR or VM image build. Otherwise the route was running the program. For example, if the deadline expires while waiting for the compiler to finish after sending [this 15-byte source](tests/data/timeout.ceru), `phase` is `wait` and both `stdin_requested` and `stdin_accepted` are 15.

| Field | How to read it |
| --- | --- |
| `started` and `phase` | Startup is `yes`, `no` or `unknown`. The phase identifies validation (`validate`), resource reservation (`reserve`), launch (`start`), transfer (`stdin`, `stdout`, `stderr`), input closure (`close-stdin`), waiting for exit (`wait`) or cleanup (`cleanup`). |
| `progress_known` | When false, the accepted and read byte counts are confirmed lower bounds. Acceptance measures bytes written to the pipe. Check the child's output for evidence of how much it processed. |
| `stdout_read` and `stderr_read` | Bytes read from each stream. The execution row's `stdout_bytes` counts retained stdout bytes. |
| `cleanup` and `cleanup_reported` | The runtime's assessment including deadlines and the underlying host's report, respectively. Status can be `absent` (no report), `complete` or `incomplete` with details such as whether the child was reaped and handles closed. |

Results for earlier routes stay in the record. Only phase names, counts and status fields enter `progress`, keeping input, output, arguments and executable paths private. Choose `verify` to try again. As before, `replay` accepts successful records.

Follow [the workflow](.github/workflows/check.yml) to exercise [JSON](tests/json.ceru), [four- and six-route comparison and replay](tests/verify.ceru) and [wrong results, stop sites and limits](tests/rejections.ceru).
