# Reading and writing JSON in Cerune

[日本語](json.ja.md) | English

In a [verification plan](../lib/plan.ceru), an empty `stdout` string means the program should print nothing. An omitted field or a `null` value needs a correction. This example uses the [json library](../lib/json.ceru) to accept only the empty string.

```cerune
import "pkg:paletta::json" as j;

fn expected(input: string) -> bool {
    j::Value::Fields { fields: obj } = j::read(input, 4096) else { return false; };
    j::Value::Text { text: output } = j::member(obj, "stdout") else { return false; };
    return output == "";
}
```

`pkg:paletta::json` assumes the consuming project registered Paletta under the name `paletta`. The [local tests](../tests/json.ceru) import `../lib/json.ceru` directly. Both take a Cerune string as input.

## Reading the result

| Input | Result of `read(input, max_bytes)` |
| --- | --- |
| `{"stdout":""}` | `Fields` with decoded names. Each entry in `names` corresponds to an entry in `values`, in input order. |
| `[1, "海", null]` | `Items` holds the JSON spelling of each element in `values`. |
| `"\u0000海"` | `Text` containing NUL followed by 海. |
| `-0.50E+400` | `Number` retains the sign, case and fractional digits in `raw`. |
| `true`, `false`, `null` | `Boolean`, `Boolean`, `Null` |
| `{"海": [1,]}` | `Error` with reason `expected-value` and offset 11 at the closing bracket. |

`member(obj, key)` returns a value of the same type, or `Missing` if the key is absent. Use `read(values[i], byte_len(values[i]))` for an array element. Choose `as_i64` or `as_u64` for integers. To echo a JSON-RPC identifier exactly, use `raw(obj, "id")`.

The older `object` API reports success in `valid`. Both `field` and `decode` also return an empty string on failure. Prefer `member` when an empty string is a valid input.

## Read an ID and a field from each line

The [example](../examples/member_space.ceru) calls `object` on each line of standard input. It prints the original spelling of the ID followed by the value of `label`. The four lines cover an empty string, an explicit `null`, an omitted field and another text value.

| Input line | `raw(obj, "id")` | `member(obj, "label")` |
| --- | --- | --- |
| `{"id":"a","label":""}` | `"a"` | `Text{text: ""}` |
| `{"id":2,"label":null}` | `2` | `Null{}` |
| `{"id":3,"count":0}` | `3` | `Missing{}` |
| `{"id":"last","label":"ok"}` | `"last"` | `Text{text: "ok"}` |

`member` calls `position(borrow obj.names, key)` to find the first matching name, then `get(borrow obj.values, index)` to read the value at that index. Borrowing both arrays saves the copies previously made when passing the object to `raw(obj, key)`.

With Cerune 0.12.0 on Windows x86-64, the smallest array heap limit that prints all four results fell from 256 B to 208 B on HIR, MIR, SSA and VM. At 207 B the program prints the last ID, then stops with `allocation-limit-exceeded`. The [registered test](../Cerune.test.toml) checks all eight output lines at 208 B.

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case json-member
```

## Convert settings to typed values

`as_text`, `as_bool`, `as_i64` and `as_u64` return `Result<T, ConversionError>`. The [rule test](../tests/json.ceru) uses the following bindings to construct a `Rule`. Each `?` returns the first conversion error to the caller.

```cerune
label: string = j::as_text(j::member(obj, "label"))?;
count: i64 = j::as_i64(j::member(obj, "count"))?;
images: opt::Option<bool> = j::optional::<bool>(j::as_bool(j::member(obj, "images")))?;
```

| Input | Result |
| --- | --- |
| Absent field | `Missing`. Wrap the conversion in `optional` for fields that allow omission to get `Ok(None)`. |
| `"images": false` | `Ok(Some(false))` preserves explicit false. |
| `null`, wrong type | `Null` and `WrongType` respectively, even for optional fields. |
| `9007199254740993` | Integer conversion preserves the exact value. Values outside the target range produce `OutOfRange`. |
| `1.0`, `1e0` | Integer conversion returns `NotInteger`. For any leading minus sign, including `-0`, `as_u64` returns `Negative`. |
| Parse error | `Invalid` carries the original reason and byte offset. Callers can supply a field name or array position for type errors. |

## Read an array one item at a time

In the [counting example](../examples/array_space.ceru), `walk` starts with `first_item(input, max_bytes, max_items)`. For each `Item`, `raw` holds the original JSON spelling, `index` is the zero-based item number and `offset` is the byte position in the input. Pass the returned cursor unchanged to `next_item(rest)`.

**Only `End { count }` confirms success for the entire input.** For example, `[7,]` yields `7` and then an `Error`. Wait for the final check before writing files or committing other effects.

```sh
cerune run-vm examples/array_space.ceru -- keep '[7,7,7]'
cerune run-vm examples/array_space.ceru --array-heap-limit 8 -- walk '[7,7,7]'
```

With Cerune 0.12.0 on Windows x86-64 we passed an array of repeated `7` values with no spaces as one argument. The table shows the smallest successful `--array-heap-limit`. HIR, MIR, SSA and VM agreed at each limit and stopped with `allocation-limit-exceeded` before printing anything one byte below it.

| Items | keep all | walk one at a time |
| ---: | ---: | ---: |
| 64 | 3,056 B | 8 B |
| 1,024 | 49,136 B | 8 B |
| 4,096 | 196,592 B | 8 B |

These figures cover the array allowance alone. Both methods retain the full input string. Larger elements and checks for duplicate object keys can require larger temporary arrays.

## Select a value inside an array field

This example reads the first name from `{"exports":[{"name":"add"}]}`. Add `import "std:option" as opt;` alongside the `j` import above. The example returns an empty string for both an empty name and a failed lookup.

```cerune
fn first_name(input: string) -> string {
    j::Indexed::Fields { fields: doc } = j::index_object(input, 32768) else { return ""; };
    opt::Option::<[j::Span]>::Some { value: rows } = j::item_spans(doc, "exports", 32) else { return ""; };
    if array_len(rows) == 0 { return ""; }
    opt::Option::<j::FieldIndex>::Some { value: first } = j::object_at(input, rows[0]) else { return ""; };
    return j::decode(j::indexed_raw(first, "name"));
}
```

- `index_object` checks the whole document. `Fields` keeps the input, decoded names and byte positions. Other valid JSON returns `Other`. An `Error` gives the reason and position.
- `item_spans` gives the start and exclusive end of each element in the original input. An empty array returns `Some` with an empty list. A missing field, a different type, too many elements or a negative limit returns `None`.
- Pass the same input and an element's span to `object_at`. It returns `Some` for exactly one object. `indexed_raw` copies just the selected value in its original JSON spelling, returning an empty string for a missing key.
- Reading a selected array or object scans those bytes again. The [export comparison](exports.en.md) uses this tradeoff to save the cost of copying whole lists of functions and parameters.

## Input and output checks

- The input limit includes every UTF-8 byte, including whitespace. An exact fit succeeds. The offset for `byte-limit` is the limit itself. Negative limits yield `invalid-limit` at zero.
- Offsets start at zero and count bytes. End of input is the input length. A duplicate name points to its second opening quote. An unpaired surrogate points to the start of its escape. An error carries only a reason and an offset.
- The root has depth 0. Each child adds 1, up to 16. Each object holds up to 64 fields. Names must be unique after decoding. String comparisons use the UTF-8 bytes. Callers decide which names to accept.
- `read_array(input, max_bytes, max_items)` also bounds the number of retained top-level items. The outer array in `[["海",2],3]` has two items. A limit of 1 reports `item-limit` at `3`. Zero admits an empty array. A different root token yields `expected-array` and a negative limit yields `invalid-limit`.
- `encode(value, max_bytes)` returns JSON in `Option::Some` when it fits. It returns `None` for excessive output, `Missing`, `Error`, malformed numbers and invalid collections. It checks each child as a single value at its actual nesting depth.
- Output preserves order and quotes the field names and top-level text. Nested values retain their internal whitespace and escapes. Applications that require canonical spelling need a conversion suited to their data.
- Each call handles one document. `read` and `read_array` allocate slots for the elements of a top-level array. The runtime also enforces its string and array memory limits and reports exhaustion as a Cerune runtime stop.

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case json
```
