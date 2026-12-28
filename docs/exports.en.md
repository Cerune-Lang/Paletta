# Compare Native and WAT exports

[日本語](exports.ja.md) | English

Before distributing two libraries built from the same sources, check that callers see the same functions and types. For example, if one version of `contrast` accepts only one argument, Paletta reports `arity` and the entry index. It reads just the two `exports.json` documents produced by Cerune.

## Try the bundled example

Run these commands at the Paletta root with Cerune v0.12.0. The first test reads the [export lists for addition and subtraction](../Cerune.test.toml). The second checks [changes in order, types and locations](../tests/export_cases.ceru).

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case exports
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case export-cases
```

## Supply the generated reports

Place [the development version of Cerune](https://github.com/Cerune-Lang/Cerune/tree/462add099d4f638ec1e42918347468dca288707f/experiments/host_calls) and Paletta in the same parent directory. Generation requires Rust and a Cerune checkout containing the Native export API. This example reverses the WAT selection order.

```sh
cd Cerune
d=$(mktemp -d)
cargo run --locked --example native_library -- "$d/native"
cargo run --locked --example wat_library -- experiments/host_calls/native/demo.ceru "$d/wat" contrast add
cd ../Paletta
cat "$d/native/exports.json" "$d/wat/exports.json" | cerune run-vm tests/exports.ceru
```

The [test reader](../tests/exports.ceru) accepts Native and WAT on consecutive lines of standard input, each up to 32,768 bytes including its line ending. Expect `match` and `2` on separate lines. Use the API below to handle the outcome in your program.

## Call from Cerune

Register the dependency as `paletta` and pass JSON strings to the [exports library](../lib/exports.ceru).

```ceru
import "pkg:paletta::exports" as exports;

fn same(native: string, wat: string) -> bool {
    exports::Comparison::Match { count: n } = exports::compare(native, wat) else { return false; };
    return n == 2;
}
```

| Result | Interpretation |
| --- | --- |
| `Match { count }` | Number of public names with matching types, function IDs and declaration locations. |
| `Different { reason, index }` | The first difference in count, name, function ID, origin, arity, parameter type or order, or result. Codes are `count`, `name`, `function`, `origin`, `arity`, `parameter` and `result`. Indices start at zero in Native order. |
| `Rejected { side, reason, index, offset }` | The indicated `native` or `wat` input failed validation. The result identifies the entry or the byte offset for a [JSON read error](json.en.md). |

A position of `-1` means it does not apply. Results contain fixed codes and numbers. Names and raw JSON stay with the caller.

## When several checks could fail

Paletta checks JSON syntax throughout the document first. A trailing comma after a 33rd function surfaces as a syntax error at the offending position. After checking the schema and generator options, Paletta finds [byte positions in the input](json.en.md) before reading individual declarations. A list of 33 functions yields `exports` even if the first declaration is invalid. A list of 33 parameters yields `parameters` even if its first type is invalid.

On Windows x86-64 with Cerune 0.12.0 we passed the same two lines from the [exports test](../Cerune.test.toml) to `tests/exports.ceru`. For these two functions, the lowest successful `--array-heap-limit` fell from [5,280 B](https://github.com/Cerune-Lang/Paletta/tree/072cfd822d2470ea866c3c5665e0d152781c3e5e) to 2,032 B. At 2,031 B all four routes (HIR, MIR, SSA and VM) stop with `allocation-limit-exceeded` before printing a result. This measures the array budget. The input string also needs memory.

## What is checked

- Each document may contain up to 32,768 bytes, 1–32 exports and 0–32 parameters per function. IDs and positions use nonnegative decimal integers that fit in `i64`. File IDs start at 1. Names use case-sensitive ASCII letters, digits and underscores with a leading letter or underscore.
- For `cerune-native-library-v1`, check Linux x86-64 GNU, `direct` or `checked`, the corresponding symbol spelling and boolean generation options. For `cerune-wat-library-v1`, check the selection index in each `wrapper` and every type mapping. An `i32` parameter or result uses Wasm `i32` and internal `i64`. For floating-point values, `cerune`, `wasm` and `internal` must all say `f32` or all say `f64`.
  A valid `f32` parameter paired with a Native `f64` gives `Different`. Mixing widths within one WAT descriptor gives `Rejected`.
- Both readers check for duplicate names and function IDs, overlapping declaration name ranges and unknown fields. Entries are paired by public name. Each pair must have the same function ID, file ID and start and end bytes. Use the same input files and loading order for both generators.
- A match establishes agreement between the declarations in the reports. Check the source contents, actual binaries, values and failure behavior through their own tests.
