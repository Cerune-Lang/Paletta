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

`member(obj, key)` returns a value of the same type, or `Missing` if the key is absent. Use `read(values[i], byte_len(values[i]))` for an array element. For integer conversion the caller chooses the target type and range in `std:num`. To echo a JSON-RPC identifier exactly, use `raw(obj, "id")`.

The older `object` API reports success in `valid`. Both `field` and `decode` also return an empty string on failure. Prefer `member` when an empty string is a valid input.

## Input and output checks

- The input limit includes every UTF-8 byte, including whitespace. An exact fit succeeds. The offset for `byte-limit` is the limit itself. Negative limits yield `invalid-limit` at zero.
- Offsets start at zero and count bytes. End of input is the input length. A duplicate name points to its second opening quote. An unpaired surrogate points to the start of its escape. An error carries only a reason and an offset.
- The root has depth 0. Each child adds 1, up to 16. Each object holds up to 64 fields. Names must be unique after decoding. String comparisons use the UTF-8 bytes. Callers decide which names to accept.
- `read_array(input, max_bytes, max_items)` also bounds the number of retained top-level items. The outer array in `[["海",2],3]` has two items. A limit of 1 reports `item-limit` at `3`. Zero admits an empty array. A different root token yields `expected-array` and a negative limit yields `invalid-limit`.
- `encode(value, max_bytes)` returns JSON in `Option::Some` when it fits. It returns `None` for excessive output, `Missing`, `Error`, malformed numbers and invalid collections. It checks each child as a single value at its actual nesting depth.
- Output preserves order and quotes the field names and top-level text. Nested values retain their internal whitespace and escapes. Applications that require canonical spelling need a conversion suited to their data.
- Each call handles one document. Reading a top-level array allocates slots for its elements. The runtime also enforces its string and array memory limits and reports exhaustion as a Cerune runtime stop.

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case json
```
