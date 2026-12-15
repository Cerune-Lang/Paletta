# ![Paletta](docs/paletta.svg)

日本語 | [English](README.en.md)

同じ Cerune プログラムを HIR・MIR・SSA・VM で実行し、期待した出力と停止位置を確かめます。Python 3.11 以降と [Cerune v0.11.0](https://github.com/Cerune-Lang/Cerune/releases/tag/v0.11.0) を用意し、Windows x64 または Linux x64 で試してください。

```sh
python -m pip install .
cerune-paletta list examples/plan.json
cerune-paletta verify examples/plan.json --case stop --compiler /path/to/cerune --record stop.record.json
cerune-paletta replay examples/plan.json --case stop --compiler /path/to/cerune --record stop.record.json
```

`/path/to/cerune` は信頼する実行ファイルのパスに置き換えます。[stop.ceru](examples/stop.ceru) は「海」を出力し、`5 / n` でゼロ除算を起こします。4経路ともそこで止まり、出力、終了コード、診断1行、理由、NodeId、UTF-8 のバイト位置が一致すると合格です。終了コードは合格時に0、不一致や実行制限で1、設定や再現条件に問題があれば2です。

## 誰が合否を決めるか

実行者の計画 → 独立した4回の実行 → [Cerune の判定プログラム](cerune_paletta/verdict.ceru) → 検証記録

ホストは OS の制限、入出力、記録を担当します。出力と診断には同じバイト列ごとに同じ番号を付けます。期待出力は0、空の診断は0です。判定プログラムは終了値、番号、理由、NodeId を含む診断の一致、式の両端を照合します。4経路すべてが同じ間違いをしたときも不合格です。判定プログラム自体の SHA-256 も記録し、試験では判定を4経路で再現します。

[Luve](https://github.com/Cerune-Lang/Luve) からは同じ計画を起動時に指定し、`paletta_verify` に `{"name":"stop"}` を渡します。検証結果の読み方は CLI と同じです。

## 作例の追加

1. [plan.json](examples/plan.json) と同じフォルダに、64 KiB 以内の UTF-8 の `.ceru` を置きます。小文字の英字で始まる英数字・ハイフン・下線の名前を使います。
2. 内容を確認し、`sha256sum` または PowerShell の `Get-FileHash` で実際のファイルの SHA-256 を求めます。名前・ファイル・小文字のハッシュ・改行を含む期待出力を登録します。
3. 異常停止が正しい場合は、`stop` に診断コードとソース内で1回だけ現れる式を指定します。[再現用データの例](examples/plan.json)で確認できます。

## 実行条件と記録

各経路は新しい一時ディレクトリで、確認したソースのコピーを読みます。標準入力は EOF で、引数と外部接続の許可は空です。初版は単一ファイルを扱い、コメントや文字列内も含めて `import` を含む入力を保守的に拒否します。登録者が選ぶコンパイラとプログラムを信頼できる環境で使ってください。未審査コードの実行には OS や仮想マシンでの隔離も必要です。

| オプション | 既定値 | 何を制限するか |
| --- | --- | --- |
| `--timeout-ms` | 5000 | 経路ごとの起動から終了までの待ち時間 |
| `--memory-mib` | 512 | Linux の仮想アドレス空間、Windows のジョブ全体のコミット量 |
| `--output-bytes` | 65536 | 1経路の標準出力と標準エラーの合計 |

上限で処理を打ち切った場合は未比較で終わります。OS による割当て失敗は終了状態で確認します。Windows では監督プロセスを含む2プロセスまでの Job Object を使います。

記録にはハッシュ、上限、出力量、判定、停止位置を残します。ソース本文や出力本文を含まないため、再実行には元の計画・入力・同じコンパイラが必要です。合格記録との比較では、条件を照合してから再実行します。ハッシュも共有前に内容を確認してください。

[Parallax](https://github.com/Cerune-Lang/Parallax) が生成した式や [Fracta](https://github.com/Cerune-Lang/Fracta) で再現した事例から、公開できる単一ファイルを選んで登録します。プロジェクト単位の検証は [Cerune の matrix](https://github.com/Cerune-Lang/Cerune/blob/master/docs/design/project-core.ja.md) を使います。

`CERUNE_BIN` にコンパイラの絶対パスを設定し、`python -m unittest discover -s tests -v` で実行試験を含めて確認できます。
