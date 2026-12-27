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

`member(obj, key)` は指定した値を同じ型で返します。名前が見つからない場合は `Missing` です。配列の要素は `read(values[i], byte_len(values[i]))` で取り出せます。整数に変換するときは、呼出し側で `std:num` の対象型と範囲を選びます。JSON-RPC の ID をそのまま返すには `raw(obj, "id")` が使えます。

従来の `object` は成否を `valid` に入れます。`field` と `decode` は読めなかった場合にも空文字列を返すので、空文字列を有効な入力として扱うときは `member` が適しています。

## 入力と出力の確認

- `read` は空白を含む入力全体を UTF-8 のバイト数で測ります。上限ちょうどまで受け付けます。`byte-limit` は上限の値、負の上限は `invalid-limit` と位置 0 を返します。
- 位置は先頭を 0 とするバイト位置です。末尾なら入力のバイト数になります。重複名は2回目の開始引用符、対のないサロゲートはそのエスケープの先頭を指します。エラーには理由と位置だけが入ります。
- 最上位の深さは 0、子の値を読むごとに 1 増え、16 まで読めます。オブジェクトごとに 64 項目までです。復号後の同名項目はエラーになります。文字列の比較は UTF-8 のバイト単位です。未知の名前を許すかは利用側で決めます。
- `read_array(input, max_bytes, max_items)` は最上位の配列で保持する要素数も制限します。`[["海",2],3]` の外側は 2 要素です。上限 1 では `3` の位置で `item-limit` を返します。上限 0 では空配列を受け付けます。配列以外の先頭には `expected-array`、負の上限には `invalid-limit` を返します。
- `encode(value, max_bytes)` は上限内の JSON を `Option::Some` で返します。上限超過、`Missing`、`Error`、不正な数値や組み立てた項目は `None` です。各要素が値 1 個として読めることと、入れ子の深さを出力前に確認します。
- 出力では順序を保ち、名前と最上位の文字列を引用します。子の値は内部の空白やエスケープも含めて元の表記を使います。比較で表記を統一したいときは用途に合う変換が必要です。
- 一度に扱うのは JSON 1 件です。最上位の配列では要素数に応じた配列も使います。入力の長さに加え、実行時には文字列と配列それぞれのメモリ上限が適用されます。実行時のメモリ不足は Cerune の停止診断で確認できます。

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case json
```
