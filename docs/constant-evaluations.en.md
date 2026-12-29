# Compare constant evaluation counts in saved IR and VM images

[日本語](constant-evaluations.ja.md) | English

Check whether IR and VM images built from the same source record the same instruction count for each constant. If constant ID `5` takes 9 instructions in the IR report and 8 in the VM report, [compare-constants](../src/compare_constants.ceru) prints `Different{id: 5, ir_steps: 9, vm_steps: 8}`. These are the instructions executed while evaluating the initializer at compile time.

## Try the bundled examples

Run these commands from the Paletta root with Cerune v0.12.0. The [first example](../Cerune.test.toml) compares entries for IDs `2` and `5`. The [next three examples](../tests/constant_evaluations.ceru) cover missing entries, duplicate IDs and the instruction limit.

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case compare-constants
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case constant-cases
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case constant-reports
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case constant-steps
```

## Inspect your own images

Use a development build of Cerune that supports `const fn` and the `constant_evaluations` field in `inspect-image --json`. Place Cerune and Paletta in the same parent directory. Run this example from Paletta to pipe each image, including its source text, directly to `inspect-image`.

```sh
dev=../Cerune/target/debug/cerune
source_file=../Cerune/examples/packet_sizes.ceru
(
    set -e
    for route in ir vm
    do
        "$dev" build "$route" --source-stdin --include-sources --stdout < "$source_file" |
            "$dev" inspect-image "$route" --image-stdin --json
    done
) | cerune project run compare-constants --manifest Cerune.toml --allow-read . --route vm
```

In this example, `Match{count: 1, steps: 120}` means that both reports recorded 120 instructions for one constant. Run `"$dev" emit-ir "$source_file"` and look for `evaluation steps=` under `const %TABLE@2` to check the count. Compiler versions can produce different counts.

For existing images in PowerShell, supply the IR and VM reports in that order, one JSON object per line.

```powershell
$dev = "../Cerune/target/debug/cerune.exe"
$ir = & $dev inspect-image ir packet.ir.json --json
$vm = & $dev inspect-image vm packet.vm.json --json
@($ir, $vm) | cerune project run compare-constants --manifest Cerune.toml --allow-read . --route vm
```

## Read the results

Pass the same two JSON strings to `compare(ir, vm)` in the [library](../lib/constant_evaluations.ceru). If you registered Paletta under the dependency name `paletta`, import `pkg:paletta::constant-evaluations`.

| Result | Meaning |
| --- | --- |
| `Match { count, steps }` | The number of matching entries and the sum of their instruction counts in one report. |
| `Unrecorded {}` | Each report omits `constant_evaluations` or supplies an empty list. |
| `Missing { side, id }` | The first ID found in only one report. The named side, `ir` or `vm`, lacks the entry. |
| `Different { id, ir_steps, vm_steps }` | The first ID with different counts, followed by both counts. |
| `Rejected { side, reason, index }` | An input error on the `ir` or `vm` side. The index starts at 0 and is −1 for the whole report. Side `pair` with reason `source` means the source hashes differ. |

Each line can contain up to 32,768 bytes including the newline. The comparison reads `cerune-image-inspection-v1` reports with `semantics_version` 1 and matching `sources.source_sha256` values. IDs start at zero or higher and increase in declaration order. Gaps are valid. Each `evaluation_steps` value is an integer from 1 through 100,000. Cerune’s `inspect-image` validates the images. Paletta reads its reports and prints only the comparison result.
