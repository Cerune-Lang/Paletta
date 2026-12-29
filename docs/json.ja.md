# Cerune で JSON を読む、書く

日本語 | [English](json.en.md)

[検証計画](../lib/plan.ceru)は `stdout` の空文字列を「出力が空のはず」と解釈します。項目を忘れたときや `null` を書いたときは計画を修正する必要があります。次の例では [json ライブラリ](../lib/json.ceru)でこの3通りを判定できます。

```cerune
import "pkg:paletta::json" as j;

fn expected(input: string) -> bool {
    j::Value::Fields { fields: obj } = j::read(input, 4096) else { return false; };
    j::Value::Text { text: output } = j::member(obj, "stdout") else { return false; };
    return output == "";
}
```

`pkg:paletta::json` は利用するプロジェクトで Paletta を `paletta` という名前で登録した場合の指定です。[このリポジトリのテスト](../tests/json.ceru)では `../lib/json.ceru` を直接読み込みます。どちらも入力には Cerune の文字列を渡します。

## 返り値の読み方

| 入力 | `read(input, max_bytes)` の返り値 |
| --- | --- |
| `{"stdout":""}` | `Fields`。名前は復号済みで、`names` と `values` は入力順に対応します。 |
| `[1, "海", null]` | `Items`。`values` に各要素の JSON 表記が入ります。 |
| `"\u0000海"` | `Text`。NUL と「海」の順に並ぶ文字列です。 |
| `-0.50E+400` | `Number`。`raw` に符号、大文字、小数部を含む元の表記が残ります。 |
| `true`、`false`、`null` | `Boolean`、`Boolean`、`Null` |
| `{"海": [1,]}` | `Error`。`reason` は `expected-value`、`offset` は閉じ角括弧の 11 です。 |

`member(obj, key)` は指定した値を同じ型で返します。名前が見つからない場合は `Missing` です。配列の要素は `read(values[i], byte_len(values[i]))` で取り出せます。整数には `as_i64` または `as_u64` を選びます。JSON-RPC の ID をそのまま返すには `raw(obj, "id")` が使えます。

従来の `object` は成否を `valid` に入れます。`field` と `decode` は読めなかった場合にも空文字列を返すので、空文字列を有効な入力として扱うときは `member` が適しています。

## 1行ずつ ID と項目を読む

[作例](../examples/member_space.ceru)は標準入力の各行を `object` で読み、ID の元の表記と `label` の値を順に表示します。空文字列、`null`、項目の省略を判別した後も、次の行を続けて読めます。

| 入力する行 | `raw(obj, "id")` | `member(obj, "label")` |
| --- | --- | --- |
| `{"id":"a","label":""}` | `"a"` | `Text{text: ""}` |
| `{"id":2,"label":null}` | `2` | `Null{}` |
| `{"id":3,"count":0}` | `3` | `Missing{}` |
| `{"id":"last","label":"ok"}` | `"last"` | `Text{text: "ok"}` |

`member` は `position(borrow obj.names, key)` で最初に一致した名前の位置を探し、`get(borrow obj.values, index)` で同じ位置の値を読みます。こうして2つの配列を借りると、従来の `raw(obj, key)` 呼出しで生じていた配列のコピーを省けます。

Windows x86-64 の Cerune 0.12.0 で上の4行を順に入力すると、最後まで表示できる最小の配列上限は HIR・MIR・SSA・VM ともに 256 B から 208 B に下がりました。207 B では最後の ID を表示した後で `allocation-limit-exceeded` が発生します。[登録試験](../Cerune.test.toml)は 208 B で全8行の出力を照合します。

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case json-member
```

## 設定を型に変換する

`as_text`、`as_bool`、`as_i64`、`as_u64` は `Result<T, ConversionError>` を返します。たとえば[テストの rule 関数](../tests/json.ceru)は次のように項目を取り出し、`Rule` 型の値にまとめます。各行の `?` は変換に失敗した時点で呼出し元にエラーを返します。

```cerune
label: string = j::as_text(j::member(obj, "label"))?;
count: i64 = j::as_i64(j::member(obj, "count"))?;
images: opt::Option<bool> = j::optional::<bool>(j::as_bool(j::member(obj, "images")))?;
```

| 入力 | 変換結果 |
| --- | --- |
| 項目なし | `Missing`。省略を許す項目だけ `optional` を使うと `Ok(None)` になります。 |
| `"images": false` | `Ok(Some(false))`。省略時と区別できます。 |
| `null`、型違い | それぞれ `Null`、`WrongType`。省略可能な項目でもエラーです。 |
| `9007199254740993` | 整数のまま正確に変換できます。対象型の範囲を超えると `OutOfRange` です。 |
| `1.0`、`1e0` | 整数の表記を求めると `NotInteger` です。`as_u64` は先頭に負号があると `-0` も含めて `Negative` を返します。 |
| 読取りエラー | `Invalid` が元の理由とバイト位置を保持します。型違いなどの判定には呼出し側で項目名や配列の位置を添えられます。 |

## 配列を1件ずつ読む

[件数を数える例](../examples/array_space.ceru)の `walk` は `first_item(input, max_bytes, max_items)` から始め、`Item` が返るたびに `next_item(rest)` に進みます。`raw` は要素の JSON 表記、`index` は先頭を 0 とする番号、`offset` は元の入力内のバイト位置です。`rest` には返された値をそのまま渡します。

**入力全体の成功は `End { count }` で確定します。** たとえば `[7,]` では最初の `7` を読んだ後で `Error` が返ります。ファイル保存などの操作は最後まで検証してから行います。

```sh
cerune run-vm examples/array_space.ceru -- keep '[7,7,7]'
cerune run-vm examples/array_space.ceru --array-heap-limit 8 -- walk '[7,7,7]'
```

Windows x86-64 の Cerune 0.12.0 で、引数に空白なしで `7` を並べた配列を渡し、成功する最小の `--array-heap-limit` を調べました。HIR・MIR・SSA・VM がすべて同じ値で成功し、1 バイト下げると出力前に `allocation-limit-exceeded` で停止しました。

| 要素数 | 全件を保持する keep | 1件ずつ読む walk |
| ---: | ---: | ---: |
| 64 | 3,056 B | 8 B |
| 1,024 | 49,136 B | 8 B |
| 4,096 | 196,592 B | 8 B |

この数値は配列用の上限だけを測ったものです。どちらも入力全文を文字列として保持します。要素が長い場合や、オブジェクトの重複名を検査する場合は作業用の配列が大きくなります。

## 配列を含む文書から必要な値を選ぶ

`{"exports":[{"name":"add"}]}` から先頭の名前を読む例です。冒頭の `j` に加えて `import "std:option" as opt;` を使います。例では名前が空の場合と読取りに失敗した場合の両方で空文字列を返します。

```cerune
fn first_name(input: string) -> string {
    j::Indexed::Fields { fields: doc } = j::index_object(input, 32768) else { return ""; };
    opt::Option::<[j::Span]>::Some { value: rows } = j::item_spans(doc, "exports", 32) else { return ""; };
    if array_len(rows) == 0 { return ""; }
    opt::Option::<j::FieldIndex>::Some { value: first } = j::object_at(input, rows[0]) else { return ""; };
    return j::decode(j::indexed_raw(first, "name"));
}
```

- `index_object` は全文を検査します。`Fields` が保持するのは入力、復号済みの名前、値のバイト位置です。他の種類の JSON なら `Other`、不正な入力なら `Error` に理由と位置が入ります。
- `item_spans` は配列の各要素について、元の文書での開始位置と終了位置の次のバイトを返します。空配列は `Some` の中が空になります。項目の欠落、配列以外の値、件数超過や負の上限では `None` を返します。
- `object_at` には同じ入力と要素の位置を渡します。範囲がオブジェクト1件に一致すれば `Some` が返ります。`indexed_raw` は選んだ値だけを元の JSON 表記で切り出します。項目が欠けていれば空文字列です。
- 選んだ配列や要素は元の入力上で再び読みます。[公開関数の比較](exports.ja.md)では、関数や引数の一覧を丸ごと文字列にする費用を抑えられます。

## 入力と出力の確認

- `read` は空白を含む入力全体を UTF-8 のバイト数で測ります。上限ちょうどまで受け付けます。`byte-limit` は上限の値、負の上限は `invalid-limit` と位置 0 を返します。
- 位置は先頭を 0 とするバイト位置です。末尾なら入力のバイト数になります。重複名は2回目の開始引用符、対のないサロゲートはそのエスケープの先頭を指します。エラーには理由と位置だけが入ります。
- 最上位の深さは 0、子の値を読むごとに 1 増え、16 まで読めます。オブジェクトごとに 64 項目までです。復号後の同名項目はエラーになります。文字列の比較は UTF-8 のバイト単位です。未知の名前を許すかは利用側で決めます。
- `read_array(input, max_bytes, max_items)` は最上位の配列で保持する要素数も制限します。`[["海",2],3]` の外側は 2 要素です。上限 1 では `3` の位置で `item-limit` を返します。上限 0 では空配列を受け付けます。配列以外の先頭には `expected-array`、負の上限には `invalid-limit` を返します。
- `encode(value, max_bytes)` は上限内の JSON を `Option::Some` で返します。上限超過、`Missing`、`Error`、不正な数値や組み立てた項目は `None` です。各要素が値 1 個として読めることと、入れ子の深さを出力前に確認します。
- 出力では順序を保ち、名前と最上位の文字列を引用します。子の値は内部の空白やエスケープも含めて元の表記を使います。比較で表記を統一したいときは用途に合う変換が必要です。
- 一度に扱うのは JSON 1 件です。`read` と `read_array` は最上位の配列の各要素を保持します。入力の長さに加え、実行時には文字列と配列それぞれのメモリ上限が適用されます。実行時のメモリ不足は Cerune の停止診断で確認できます。

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case json
```
