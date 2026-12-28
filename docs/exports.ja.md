# Native と WAT の公開関数を比較する

日本語 | [English](exports.en.md)

同じソースから作った2つのライブラリを配る前に、どちらでも同じ関数を同じ型で呼べるか確認します。たとえば、片方の `contrast` が引数を1個しか受け取らなければ、Paletta は `arity` とその関数の掲載位置を返します。入力は Cerune が生成した2件の `exports.json` だけです。

## まず同梱例で試す

Cerune v0.12.0 で Paletta のルートから実行します。最初のテストは [加算と減算の公開一覧](../Cerune.test.toml)を読み、次のテストは[項目の順序、型、位置を変えた例](../tests/export_cases.ceru)を調べます。

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case exports
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case export-cases
```

## 生成した2件をそのまま渡す

同じディレクトリに [Cerune の開発版](https://github.com/Cerune-Lang/Cerune/tree/462add099d4f638ec1e42918347468dca288707f/experiments/host_calls) と Paletta を用意します。生成には Rust と Native 公開 API を含む Cerune が必要です。次は WAT 側の公開順を逆にしています。

```sh
cd Cerune
d=$(mktemp -d)
cargo run --locked --example native_library -- "$d/native"
cargo run --locked --example wat_library -- experiments/host_calls/native/demo.ceru "$d/wat" contrast add
cd ../Paletta
cat "$d/native/exports.json" "$d/wat/exports.json" | cerune run-vm tests/exports.ceru
```

[テスト用の読取り例](../tests/exports.ceru)は標準入力から Native、WAT の順に改行を含めて各 32,768 バイトまで1行ずつ読みます。結果は `match` と `2` の2行です。自動判定には次の API を使えます。

## Cerune から呼ぶ

依存名を `paletta` として登録し、[exports ライブラリ](../lib/exports.ceru)に JSON 文字列を渡します。

```ceru
import "pkg:paletta::exports" as exports;

fn same(native: string, wat: string) -> bool {
    exports::Comparison::Match { count: n } = exports::compare(native, wat) else { return false; };
    return n == 2;
}
```

| 戻り値 | 読み方 |
| --- | --- |
| `Match { count }` | 型、関数番号、宣言位置が一致した公開名の数です。 |
| `Different { reason, index }` | 件数 `count`、名前 `name`、関数番号 `function`、宣言位置 `origin`、引数の数 `arity`、引数の型または順序 `parameter`、戻り値 `result` のどこが違うかを返します。位置は Native の掲載順で先頭が 0 です。 |
| `Rejected { side, reason, index, offset }` | `native` または `wat` の入力に問題があります。該当する項目番号、[JSON の読取りエラー](json.ja.md)なら先頭からのバイト数を返します。 |

位置が該当しないときは `-1` です。結果には固定の理由と数値だけが入り、関数名や JSON 本文は入力元に残ります。

## 誤りが複数あるとき

まず文書全体の JSON を検査するので、33 個目の関数の後に余計なコンマがあれば、その位置での構文エラーが先に分かります。次にファイル形式と生成設定を確認し、[元の入力中の位置](json.ja.md)を調べてから各関数を読みます。先頭の宣言が不正でも関数が 33 個なら `exports`、最初の引数の型が不正でも引数が 33 個なら `parameters` です。

[テストの exports 入力](../Cerune.test.toml)の2関数を Windows x86-64、Cerune 0.12.0 で比較しました。`tests/exports.ceru` に同じ2行を渡したとき、比較が成功する最小の `--array-heap-limit` は [変更前](https://github.com/Cerune-Lang/Paletta/tree/072cfd822d2470ea866c3c5665e0d152781c3e5e)の 5,280 B から 2,032 B に下がりました。HIR・MIR・SSA・VM すべてで 2,031 B にすると結果を出す前に `allocation-limit-exceeded` で停止します。この値は配列に使うバイト数を表します。入力文字列には別途メモリが必要です。

## 照合の範囲

- 1件 32,768 バイト以内、公開関数 1～32 個、引数は各 0～32 個です。数値の ID と位置は 0 以上の `i64` に収まる十進整数で、ファイル番号は 1 以上です。名前は ASCII の英数字と下線を使い、先頭の数字を除きます。大文字小文字を区別します。
- `cerune-native-library-v1` は Linux x86-64 GNU、`direct` または `checked`、対応するシンボル名、生成設定の真偽値を調べます。`cerune-wat-library-v1` は掲載順に付く `wrapper` と型の対応を検査します。引数と戻り値の `i32` は Wasm でも `i32`、内部では `i64` です。浮動小数点数では `cerune`、`wasm`、`internal` の3項目がすべて `f32` またはすべて `f64` になります。
  WAT の引数が `f32` で Native が `f64` なら `Different`、WAT の同じ引数の3項目で型が混ざっていれば `Rejected` を返します。
- 両方の一覧で名前や関数番号の重複、宣言名の範囲の重なり、未知の項目を検査します。対応付けには公開名を使い、関数番号と宣言名のファイル番号・開始バイト・終了バイトも照合します。入力ソース一式と読み込み順は両経路でそろえてください。
- 一致が示すのは公開一覧の対応です。ソース本文の同一性、実際のバイナリ、計算結果、失敗時の挙動は各成果物を使った試験で確認します。
