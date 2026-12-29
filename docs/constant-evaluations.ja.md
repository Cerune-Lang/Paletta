# 保存した IR と VM で定数の評価命令数を比べる

日本語 | [English](constant-evaluations.en.md)

同じソースから IR と VM を作ったとき、定数ごとに記録された命令数が一致するかを調べます。たとえば定数 ID `5` が IR で 9 命令、VM で 8 命令なら、[compare-constants](../src/compare_constants.ceru) は `Different{id: 5, ir_steps: 9, vm_steps: 8}` と表示します。命令数はコンパイル中に初期値を計算したときの回数です。

## 同梱例で試す

Paletta のルートで Cerune v0.12.0 を使います。[最初の例](../Cerune.test.toml)は ID `2` と `5` の記録を照合します。[続く 3 例](../tests/constant_evaluations.ceru)では記録の欠落、ID の重複、命令数の上限などを確かめます。

```sh
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case compare-constants
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case constant-cases
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case constant-reports
cerune project test --manifest Cerune.toml --tests Cerune.test.toml --allow-read . --case constant-steps
```

## 自分で作ったデータを調べる

`const fn` と `inspect-image --json` の `constant_evaluations` に対応した開発版 Cerune を用意します。次の例では Cerune と Paletta を同じ親フォルダに置きます。Paletta のルートで実行すると、ソースを含む保存データがパイプを通って `inspect-image` に届きます。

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

この例の `Match{count: 1, steps: 120}` は、命令数を記録した定数が 1 件あり、両方で 120 命令だったという意味です。開発版の `"$dev" emit-ir "$source_file"` で `const %TABLE@2` の下の `evaluation steps=` を見ると、同じ数を確認できます。コンパイラの版によって命令数が変わることがあります。

すでに保存したファイルを PowerShell で調べる場合も、IR、VM の順に各 1 行の JSON を渡します。

```powershell
$dev = "../Cerune/target/debug/cerune.exe"
$ir = & $dev inspect-image ir packet.ir.json --json
$vm = & $dev inspect-image vm packet.vm.json --json
@($ir, $vm) | cerune project run compare-constants --manifest Cerune.toml --allow-read . --route vm
```

## 結果の読み方

[ライブラリ](../lib/constant_evaluations.ceru)の `compare(ir, vm)` にも同じ 2 件の JSON 文字列を渡せます。Paletta を依存名 `paletta` で登録した場合の読み込み先は `pkg:paletta::constant-evaluations` です。

| 結果 | 確認できること |
| --- | --- |
| `Match { count, steps }` | 記録が一致した定数の件数と、片方の報告にある命令数の合計です。 |
| `Unrecorded {}` | 両方とも記録が空か、`constant_evaluations` が省略されています。 |
| `Missing { side, id }` | `ir` または `vm` の片方にだけ欠けている最初の ID です。`side` はその ID が欠けた側です。 |
| `Different { id, ir_steps, vm_steps }` | 最初に命令数が違った ID と両方の命令数です。 |
| `Rejected { side, reason, index }` | `ir` または `vm` の入力に問題があります。`index` は記録の先頭を 0 とし、報告全体なら −1 です。`pair` と `source` の組合せはソースの SHA-256 が違うことを示します。 |

入力は改行を含めて 1 行 32,768 バイトまでです。比較には `cerune-image-inspection-v1` の `semantics_version` が 1 で、`sources.source_sha256` が等しい報告を使います。`id` は 0 以上で、記録された順に増えます。番号は飛んでも構いません。`evaluation_steps` は定数ごとに 1～100,000 の整数です。Paletta は報告を読み、照合結果だけを表示します。保存データ自体の検査は Cerune の `inspect-image` が受け持ちます。
