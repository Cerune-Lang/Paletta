# ![Paletta](docs/paletta.svg)

日本語 | [English](README.en.md)

同じ Cerune のソースを HIR・MIR・SSA・VM で実行し、期待した出力と停止位置を確かめます。計画の読取り、起動、照合、再現はすべて Cerune で書いています。

| 検証計画の指定 | 実行する経路 | 作例 |
| --- | --- | --- |
| 省略または `"images": false` | HIR・MIR・SSA・VM | [ゼロ除算](examples/stop.ceru)、[パケットの残りバイト数](examples/numeric/program.ceru)、[関数の選択](examples/callbacks/program.ceru)、[ゼロ除算からの回復](examples/runtime/program.ceru) |
| `"images": true` | 上記の4経路と、保存した IR・VM | [加算](examples/sum.ceru)、[配列の添字エラー](examples/array.ceru)、[行のコピー](examples/matrix.ceru)、[受信記録（開発版）](examples/receipt/program.ceru)、[回復後の再実行（開発版）](examples/runtime/plan.json) |

[Native と WAT の公開関数を比較する](docs/exports.ja.md)例では、同じソースから生成した公開一覧を読み、引数の順序や型、戻り値、宣言位置の違いを調べます。

[保存した IR と VM で定数の評価命令数を比べる](docs/constant-evaluations.ja.md)例では、同じ定数の初期値を計算した命令数が違うときに、定数 ID と両方の命令数を表示します。

## 準備

Windows x64 または Linux x64 用の [Cerune v0.12.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.12.0) から `cerune-kit` を展開し、`cerune` のあるディレクトリを PATH に加えます。

## プロジェクトを確認する

```sh
cerune project check --manifest Cerune.toml --allow-read . --sources
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read .
cerune project plan paletta --manifest Cerune.toml --route vm
```

[登録一覧](Cerune.toml)には、設定を作る `configure`、検証する `paletta`、他のアプリから使える [`json`](docs/json.ja.md)・[`exports`](docs/exports.ja.md)・[`constant-evaluations`](docs/constant-evaluations.ja.md)・`cisa`・`plan`・`verify`・`evidence` があります。[テスト](Cerune.test.toml)では、子プロセスの起動権限を使わずに各例を4経路で確認できます。

[JSON の使い方](docs/json.ja.md)では、設定を型に変換する例と、長い配列を1件ずつ読む例を試せます。

`project test` に `--case configure-linux` または `--case configure-windows` を付けると、保存先を指定せずに設定を作る例を試せます。`process.json` を書く前に `std:fs` の6行5列で `unconfigured` と報告し、出力が空なら合格です。`--case configure-usage` では Linux 用の引数から監督プログラムのパスを省き、使い方を表示して終了することを確認します。

[CI](.github/workflows/check.yml) は加算結果とゼロ除算までの出力・停止位置を4経路で照合します。v0.11.0 でも、上の `project test` に `--case sum` または `--case stop` を付けてこの2例を試せます。

次の例では、[読取り・新規作成・起動の許可](Cerune.permissions.toml) を確認してから、`project plan` が表示した SHA-256 を使います。以下の値は同梱版です。変更したときは許可する名前を確認して値を更新してください。

Paletta のディレクトリで設定用のフォルダと子プロセス用の空フォルダを作り、下のどちらかを実行します。各パスは信頼できる実際の絶対パスに置き換えます。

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

[設定プログラム](src/configure.ceru) は target/process.json を新規作成します。登録する実行先は compiler の1件です。Linux では同じキットの監督用プログラムがメモリ制限を確認してから子を起動します。Windows 上で Linux を試す場合は WSL 2 を選びます。

## 実行結果を照合する

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- list plan.json
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- verify plan.json array array.record.json
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- replay plan.json array array.record.json
```

`list` も登録したコンパイラで SHA-256 を求めます。`compiler-digest-failed` が出たら、まず `--process-config` と実行対象 `compiler` を確認します。`plan-digest-failed` は計画、`source-digest-failed` はソースの SHA-256 を取得する段階で止まったことを示します。`invalid-plan` の場合は、計画の書式やソースと登録値の一致を確認します。

ライブラリからは [`plan::load_checked`](lib/plan.ceru) の戻り値で同じ理由を判定できます。従来の `plan::load` は失敗すると空の計画を返します。

[array.ceru](examples/array.ceru) は `["青空"]` と改行を出力し、次の `a[1]` で停止します。6経路とも先行出力の11バイト、理由、式の位置、NodeId を照合します。

[matrix.ceru](examples/matrix.ceru) では、座席表をコピーしてから元の表の2列目を 2 から 8 に変えます。上の verify と replay で array を matrix に、array.record.json を matrix.record.json に替えると、6経路で更新後の表と保存した表を照合できます。

```text
[[1, 8, 3]]
[[1, 2, 3]]
```

[計画](examples/plan.json) で `"images": true` を選ぶと、ソースの上限は 16 KiB です。Paletta は登録したコンパイラでソース付きの IR と VM を作り、標準入力で同じコンパイラに渡して実行します。[IR と VM の上限](#保存する-ir-と-vm-の上限を選ぶ)はそれぞれ既定で 128 KiB です。再現時には両方を作り直します。生成に失敗するとその経路の `stage` は `build`、全体の `agreement` は `null` になります。記録には判定に必要な数値と理由だけを残します。

[stop.ceru](examples/stop.ceru) は「海」と改行の4バイトを出力し、5 / n でゼロ除算を起こします。4経路ともその式で停止し、先行出力、理由、NodeId を含む診断が一致すると合格です。[sum](examples/sum.ceru) の期待値は16と改行です。

[関数を選ぶ例](examples/callbacks/program.ceru)では、時間あたりと日あたりの計算が、どちらも `total` を表示してゼロ除算で止まります。[計画](examples/callbacks/plan.json)の 2 件は、同じプログラムに対して停止を期待する式だけを変えています。

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/callbacks --process-config target/process.json -- verify plan.json selected
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/callbacks --process-config target/process.json -- verify plan.json other-site
```

実際に選ばれるのは時間あたりの計算です。全経路が `total / hours` で止まるため、両方とも `agreement` は true です。`selected` は合格し、`total / days` を期待した `other-site` は `passed` が false になります。配布版 v0.12.0 は 4 経路で確認できます。[Cerune #754](https://github.com/Cerune-Lang/Cerune/pull/754) を含む開発版では、計画のコピーで両方のケースに `"images": true` を追加すると保存した IR・VM も照合できます。

| JSON の値 | 意味 |
| --- | --- |
| passed | 期待値との一致と指定した全経路の一致を両方確認したときだけ true。自動試験ではコマンドの正常終了とこの値を確認します。 |
| agreement | 指定した全経路で出力・診断・終了値が一致したか。時間超過などで中断した場合は null。 |
| stop | 一致した診断の理由、NodeId、元の UTF-8 の開始位置と末尾の次の位置。 |

記録名を省くと標準出力だけで確認できます。記録は新規作成で、再現には同じ計画とソース、コンパイラが必要です。v2 は各 SHA-256、判定、出力量、停止位置を記録します。本文や実行パスは手元に残し、共有前にハッシュも確認してください。旧 Python 版の記録を使う場合は[当時の版](https://github.com/Cerune-Lang/Paletta/tree/323c4ee4f6970394a012ca841813bcfd5ec5b375)を使います。

### 数値の標準モジュールを使う

Cerune v0.12.0 で、8 バイトのパケットがあと何バイトでそろうかを調べます。[検証計画](examples/numeric/plan.json)では、`cases` の中の `numeric` に `"numeric_imports": true` を指定し、配布版で 4 経路を試せるように `images` を省いています。

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/numeric --process-config target/process.json -- verify plan.json numeric
```

[作例](examples/numeric/program.ceru)は `num::parse_u64` で受信済みのバイト数を読みます。`"005"` なら残りは `3`、`"8"` なら `0` です。数字以外を含む `"5x"` では `invalid`、8 を超える `"9"` では `too many` を出力します。4 経路でこの 4 行が計画と一致すると、結果の `passed` が `true` になります。

`numeric_imports` が `true` のときは、ソースの先頭に次の宣言をそれぞれ 1 回まで、どちらの順でも書けます。別名と空白は表のとおりにし、1 行に 1 つずつ、改行には LF または CRLF を使います。

| 宣言 | 用途 |
| --- | --- |
| `import "std:num" as num;` | Cerune v0.12.0 で文字列から整数を読む |
| `import "std:num::format" as fmt;` | [Cerune #753](https://github.com/Cerune-Lang/Cerune/pull/753) を含む開発版で整数を文字列にする。`fmt::hex_u64(255u64)` は `"ff"` を返す |

宣言の後に `import` という綴りがあると、コメントや文字列の中でも `invalid-plan` になります。`numeric_imports` と `runtime_imports` の両方が省略または `false` の場合、ソースの先頭から同じ検査を行います。

`target/process.json` に登録した Cerune が標準入力から `import` を含むソースを IR と VM に保存できる場合は、`numeric` に `"images": true` を追加すると 6 経路で同じ 4 行を照合できます。v0.12.0 で追加すると `saved-ir` が `build-failed` になります。先の 4 経路が一致しても、全体の `passed` は `false`、`agreement` は `null` です。

### ゼロ除算の後も計算を続ける

[時間あたりの値を求める例](examples/runtime/program.ceru)は、120 を 2、0、3 で順に割ります。`rt::attempt` でゼロ除算の理由を受け取るため、最後の計算まで進みます。[計画](examples/runtime/plan.json)の `stdout` には `60`、`division-by-zero`、`40` の 3 行を指定し、`stop` は省きます。各経路の実行記録は `exit` が `0`、`stop` が `null` になります。

Cerune v0.12.0 では `recover` で 4 経路を照合できます。

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/runtime --process-config target/process.json -- verify plan.json recover
```

IR 71 と VM 64 に対応する開発版の Cerune を `compiler` に登録すると、`recover-images` で保存後の実行を含む 6 経路を照合できます。上のコマンドの末尾を `verify plan.json recover-images program.record.json` に替えると記録を作成できます。次に `replay plan.json recover-images program.record.json` で再現します。

`"runtime_imports": true` のケースでは、先頭行に `import "std:runtime" as rt;` を 1 回だけ書けます。表記と空白はこの例に合わせ、改行は LF または CRLF にします。`numeric_imports` と `runtime_imports` を両方 `true` にした場合や、後続の行に `import` がある場合は `invalid-plan` になります。コメントや文字列も検査します。たとえば 2 行目に `import "std:fs" as fs;` を足すと、計画の読込み時に `invalid-plan` になります。

### 保存する IR と VM の上限を選ぶ

`image_bytes` を指定できるのは `"images": true` のケースだけです。値は 1 から 1048576 までの整数で、省略時は 131072 バイトです。ソースを含む IR と VM に同じ上限がかかるので、大きい方が収まる値を選びます。

[受信記録の例](examples/receipt/program.ceru)は `const fn` で残りのバイト数を求め、`std:num::format` でパケット番号を 16 進数にします。[Cerune #752](https://github.com/Cerune-Lang/Cerune/pull/752) と [#753](https://github.com/Cerune-Lang/Cerune/pull/753) を含む開発版で試したところ、IR は 524,916 バイト、VM は 553,313 バイトでした。[計画](examples/receipt/plan.json)の `receipt` には `"image_bytes": 600000` を指定しています。既定より大きな値を使うときは、実行者も `configure` の `--image-bytes` でその容量を確保します。引数の範囲と既定値は計画と同じです。

1. 新しいフォルダ `target/receipt` を作ります。上の `configure` コマンドで `--file-root target/receipt` を指定し、登録するコンパイラには開発版の絶対パスを使います。引数の最後に `--image-bytes 600000` を追加します。Linux では監督プログラムのパスの後です。
2. 作成した `target/receipt/process.json` を次のコマンドで選びます。

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root examples/receipt --process-config target/receipt/process.json -- verify plan.json receipt
```

次の 3 行が作例の期待出力です。最後の `true` は実行時の判定が定数と一致したことを表します。`verify` は 6 経路の照合結果を JSON で返します。

```text
packet=0x1af0 received=5 missing=3
packet=0x1af0 received=8 missing=0
true
```

### 失敗した経路を調べる

`passed` が `false` なら、`routes` の各行で `status` を確認します。`timeout` は時間超過、`output-limit` は出力量の超過です。どちらもその経路で検証が終わり、`agreement` は `null` になります。

`mismatch` は実行結果が計画と違うことを示します。標準出力が違う行だけに `stdout_diff` が付きます。例えば、[ゼロ除算の例](examples/stop.ceru)で計画に `"海\r\n"` と書き、実際には `"海\n"` が出た場合、出力に関する項目は次のようになります。

```json
{
  "stdout_bytes": 4,
  "stdout_diff": {"expected_bytes": 5, "offset": 3, "line_endings_only": true},
  "stdout_matches": false
}
```

`offset` は先頭を 0 として数えた UTF-8 の最初の不一致位置です。ここでは「海」の3バイトが一致し、次の改行で違いが現れます。片方が先に終わった場合は短い方のバイト数です。`line_endings_only` が `true` なら、両方の CRLF を LF にそろえると全文が一致します。合否は元のバイト列で決まるため、計画の改行とプログラムの出力を確認してください。記録には長さと位置、判定だけが加わります。

### 保存した出力から最初に違う行を探す

[compare-output](src/compare_output.ceru) は元の処理を繰り返さずに、手元の出力を比較します。標準入力の 1 行目に期待値、2 行目に実際の出力を、それぞれ JSON 文字列で渡します。次のシェルと PowerShell の例はどちらも「海」の後の LF と CRLF を比べます。

```sh
printf '%s\n' '"海\n"' '"海\r\n"' | cerune project run compare-output --manifest Cerune.toml --allow-read . --route vm
```

```powershell
'"\u6d77\n"', '"\u6d77\r\n"' | cerune project run compare-output --manifest Cerune.toml --allow-read . --route vm
```

```text
Different{offset: 3, line: 1, byte_in_line: 4, expected_bytes: 4, actual_bytes: 5, line_endings_only: true}
```

`offset` は先頭を 0、`line` と `byte_in_line` は 1 から数え、LF で次の行に進みます。「海」は UTF-8 で 3 バイトなので、最初の違いは 1 行目の 4 バイト目です。両方を `"海\n"` にすると `Matched{bytes: 4}` が返ります。v2 の JSON 記録と `replay` は従来どおり使えます。

入力は改行込みで 1 行 16,384 バイトまでです。超えると Cerune の入力エラー `limit-exceeded` になります。行の不足は `missing-expected` または `missing-actual`、JSON 文字列の誤りは `invalid-expected` または `invalid-actual`、余分な行は `extra-input` と表示します。結果には判定と数値だけを表示します。手元の共有可能なテストデータを使ってください。

### 保存した Paletta で同じ記録を確かめる

例として、公開版 v0.12.0 で上の `verify` を実行して作った `examples/array.record.json` を使います。`target/process.json` に登録したコンパイラはそのままにして、以下の2行は [Cerune の開発版 616d271e](https://github.com/Cerune-Lang/Cerune/blob/616d271e6adab632412e37d788bf3c993a7f9e1f/docs/design/owned-routes.ja.md#保存したアプリで子プロセスを実行する) で実行します。Paletta 自体を IR に保存して起動し、配列の例を先ほどと同じ6経路で検証します。

```sh
cerune project build ir paletta --manifest Cerune.toml --allow-read . --include-sources -o target/paletta.ir.json
cerune run-image ir target/paletta.ir.json --manifest Cerune.toml --target paletta --permissions-sha256 "$pin" --file-root examples --process-config target/process.json -- replay plan.json array array.record.json
```

`replay` は登録したコンパイラをもう一度起動します。成功時は元の記録と同じ JSON が出力され、`passed` と `agreement` がともに `true` になります。保存 VM でも試すには、両方の行で `ir` を `vm` に置き換えてください。ファイル名は `target/paletta.vm.json` になります。

## 仮想 CPU とカーネルの記録を読む

### 命令記録の最初の違いを探す

[Cisa の内蔵 ROM](https://github.com/Cerune-Lang/Cisa/tree/386a2fa9e1fdfa638583cf1a38c99ce4e0eda6c7) を HIR と VM で実行します。Cisa と Paletta を同じ親フォルダに置き、Paletta から次を実行すると、`Identical{steps: 17}` と表示されます。二つの記録の間に空行を一つ入れます。

```sh
(
    set -e
    cd ../Cisa
    cerune project run cpu --manifest Cerune.toml --allow-read . --route hir -- --trace
    printf '\n'
    cerune project run cpu --manifest Cerune.toml --allow-read . --route vm -- --trace
) | cerune project run trace-cisa --manifest Cerune.toml --allow-read . --route vm
```

[比較例](Cerune.test.toml)では、`OUT` の値と命令記録に続く `HALT` で、比較先のレジスタ r7 だけを変えています。

```text
Different{step: 2, line: 3, offset: 188, field: "r7"}
```

- `step` は実行順、`line` は先頭の記録の行番号で、ともに 1 から数えます。`OUT` の値は直後の命令に対応し、末尾の停止メッセージなどは `step: 0` です。`offset` は改行を含む元の記録の先頭から数えたバイト数です。
- [比較関数](lib/cisa.ceru) に改行を含む文字列を 1 行ずつ配列にして渡すと、最初の差が基準側のどの項目に当たるかを返します。表示するのは位置と項目名だけです。各記録は最大 202 行、1 行は改行込みで 256 バイトまでです。
- Paletta は行頭の `{pc: `（末尾の空白を含む）で命令行を見分けます。`OUT` の出力が重複し、片方だけが命令行になった場合などは `field: "line-kind"` を返します。命令の順番と出力は [Cisa の試験](https://github.com/Cerune-Lang/Cisa/blob/386a2fa9e1fdfa638583cf1a38c99ce4e0eda6c7/scripts/check_cpu.py) で検証します。
- `Different` と `Rejected` も正常終了します。自動判定では終了コードと標準出力を確認し、期待した命令数の `Identical`（命令行を含む両記録がバイト単位で一致）を合格とします。

### 以前の単一ファイル版の実行記録を確認する

1. 空の `target/rom` に[計画](examples/cisa/plan.json)を置き、[Cisa の cpu.ceru](https://github.com/Cerune-Lang/Cisa/blob/6ee672a9bb2fa57e00bf0363f7479b25648f3a4d/src/cpu.ceru) を LF のまま `program.ceru` として保存します。
2. 上で用意した設定を使って次を実行します。Cisa の17命令の ROM はスタックから 20、10 を取り出し、入れ子の呼出しで 12 を計算します。4経路で改行を含む9バイトを照合します。

```sh
cerune project run paletta --manifest Cerune.toml --allow-read . --route vm --permissions-sha256 "$pin" --file-root target/rom --process-config target/process.json -- verify plan.json cisa program.record.json
```

[記録を読むライブラリ](lib/evidence.ceru)の `cisa` は、指定したコンパイラの SHA-256 とこの計画から作った成功時の記録を、保存した v2 全文と照合します。`boot_iso` は [LiseOS の起動試験](https://github.com/Cerune-Lang/LiseOS/tree/63922ec2eedc7366c790da0e1c22a2eecc9a049e)の `liseos.entry.json` で機種、入口、到達結果、指定した ELF の SHA-256 を確認して ISO の SHA-256 を返します。

どちらも手元の記録を読みます。実行元は信頼できる CI の実行番号などで確認してください。再実行する場合は上の `verify` を `replay` に変えます。対象はレビューした Cisa のみです。

## 作例を加える

1. [計画](examples/plan.json) と同じ場所に、64 KiB 以内の単一ファイルを置きます。名前は英小文字で始め、英小文字・数字・ハイフン・下線を使います。拡張子は .ceru です。
2. 内容を審査し、ファイルの SHA-256 を小文字で登録します。改行も含めた期待出力と、停止を期待する場合は理由と1か所だけに現れる式を登録します。最大64件です。
3. `[run.paletta]` の `file-read` に追加した入力・再現用の記録名、`file-create` に新規の記録名を登録し、変更後の許可を確認します。
4. [Luve](https://github.com/Cerune-Lang/Luve) でも同じ計画を指定し、paletta_verify から名前で試せます。

[実行器](lib/verify.ceru) が渡すのは確認済みのソースと固定の引数です。数値の標準モジュールや `std:runtime` を使う場合も、作例に与える接続の許可は空で、標準入力は EOF です。

各回の上限は 5 秒です。プログラムの実行中は標準出力と標準エラーを各 64 KiB まで取得し、合計 64 KiB 以内なら出力量の検査を通ります。これらの上限は `image_bytes` を増やしても同じです。IR と VM の生成時は、1 回ごとに標準出力を `image_bytes` の値（既定は 128 KiB）まで、標準エラーを 4 KiB まで取得します。

以前の設定をお使いの場合は、空のディレクトリで `configure` を実行して `process.json` を作り直してください。上の設定では Windows の Job 全体のコミット量、Linux の各プロセスのアドレス空間を 512 MiB に制限します。未審査コードを実行する場合は OS や仮想マシンでの隔離も必要です。

### 時間切れが起きた箇所を読む

`status` が `timeout` の行には、[子プロセスの報告](lib/verify.ceru)から取り出した `progress` が入ります。`stage` が `build` なら保存用の IR・VM を作っている途中で、それ以外はプログラムの実行中です。たとえば [15 バイトの入力](tests/data/timeout.ceru)をすべて渡した後、終了を待っている間に上限を迎えると、`phase` は `wait`、`stdin_requested` と `stdin_accepted` はともに 15 になります。

| 項目 | 読み方 |
| --- | --- |
| `started` と `phase` | 起動は `yes`・`no`・`unknown` のいずれかです。工程は検査 `validate`、資源確保 `reserve`、起動 `start`、転送 `stdin`・`stdout`・`stderr`、入力終了 `close-stdin`、終了待ち `wait`、後処理 `cleanup` です。 |
| `progress_known` | `false` のとき、入力の受理数と出力の読取り数は確認できた下限です。受理数はパイプへの書込み量で、子の処理がどこまで進んだかはその後の出力でも確認します。 |
| `stdout_read` と `stderr_read` | 各出力から読んだバイト数です。実行結果の行にある `stdout_bytes` は、そのうち保持できた標準出力の長さです。 |
| `cleanup` と `cleanup_reported` | 順に、期限を含む実行時の判定と接続先から届いた報告です。`absent` は報告なし、`complete` は後処理完了、`incomplete` は回収やハンドル解放などの確認が残った状態です。 |

記録には先に完了した経路も残ります。`progress` は工程名、件数、状態だけを伝えるため、入力や出力の本文、コマンド引数、実行ファイルのパスは手元で管理できます。再試験は利用者が `verify` を選んで開始します。`replay` の対象は従来どおり成功した記録です。

[CI の手順](.github/workflows/check.yml)で [JSON](tests/json.ceru)、[4経路・6経路と再現](tests/verify.ceru)、[誤答・停止理由・上限](tests/rejections.ceru) を試せます。
