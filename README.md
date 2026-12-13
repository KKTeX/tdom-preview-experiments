# TDOMの三段階プレビューの評価

## ALESS · 537試行の実験資料 / Replication materials

[再現手順・実験番号の対応表](aless-sky/reproduction/) · [原稿と全図版](aless-sky/paper/) · [25ページ版PDF](aless-sky/paper/sky25.pdf) · [編集前後の対応](aless-sky/design.json) · [全測定値](aless-sky/no-wait/results/trials.csv)

[固定版のダウンロード（ZIP）](https://codeload.github.com/KKTeX/tdom-preview-experiments/zip/refs/tags/aless-sky-v1) には、架空の英語論文の原稿、図版、画面記録、再集計コードが含まれる。展開後、ルートで次を実行すると、サーバーを起動せずに記録を検査し、各実験の中央値と四分位数を再計算できる。

    python3 aless-sky/reproduction/verify.py > summary.csv

測定に使ったエンジンも取得する場合は再現手順の再帰クローンを使用する。以下の旧実験は、別の原稿と評価条件による記録である。

## 評価対象の版

現行の測定では、TDOMの `claude/ship-local-frontier` のコミット `a3ffef9593b7dbfd6c5fe7098d0c25dafc153a64` を使用した。既存の [12月7日の測定結果](results/findings.md) は `ca21f5737390631fbf1c529bfe4bff60e6c637a0` で取得した。旧測定の再現には実験リポジトリの `38e0d5e` と同版のサブモジュールを使用する。

即描き（仮表示）、パッチ（局所組版結果の差し替え）、正規版（全文を組版した確定表示）の寄与を、同じ編集を再生する除去実験で調べる。

- [実験結果と考察 / Results in English and Japanese](results/findings.md)
- [実験計画](PLAN.md)
- [英文LaTeX試験文書と共有素材](fixtures/)
- [編集ケース生成・基準PDF作成スクリプト](prepare.py)
- [評価対象エンジン](engine) はGitサブモジュールで版を固定した。取得には git clone --recurse-submodules を用いる。

Python 3、TeX Live、LuaLaTeX、latexmkを使用する。例えば以下のコマンドは、一段組文書の数式を編集し、編集後の基準PDFを新規ディレクトリに生成する。

    python3 prepare.py 1col_plain formula runs/formula-01

出力は runs/formula-01/1col_plain.pdf。引数 --help で文書と編集の一覧を表示できる。元の入力は fixtures に保持する。写真の出典とライセンスは fixtures/assets/image-source.json に記録した。

## Pilot results / 予備測定

- [English and Japanese report / 日英の実験結果](results/reference-pilot.md)
- [Fresh reference builds / 新規ビルド](results/pilot.csv)
- [Direct LuaLaTeX measurements / 単回実行](results/single-pass.csv)

To reproduce both measurements from the repository root, run the following commands sequentially. Both output directories must be new. Page comparison requires Poppler's `pdftoppm`.

    python3 pilot.py runs/reference-pilot
    python3 single_pass.py runs/reference-pilot runs/single-pass

## Live viewer and supplementary experiments / 実機測定と補足実験

The [screen protocol](results/screen-method.md) specifies what the five interventions change, how a screenshot is scored, and which computations remain shared. The [follow-up protocol](results/followup-protocol.md) defines the six sentinel cases, the rehearsal and the three-edit burst. The operational definitions matter particularly for two-column and mixed-layout documents: the stock viewer can retain canonical pages instead of showing provisional glyphs.

全5構成を6文書・4編集で調べる。部分組版の速度、同じ組版出力の描画範囲、旧位置と新位置の違い、ページ一括と領域別の提示規則は、それぞれの入力をそろえた補足実験で測る。各プログラムは生成物を新規ディレクトリに書き込む。実行は逐次とし、TeXの常駐プロセスやChromeを使う測定を重ねない。

After the reference pilot, reproduce the comparisons below. The independent screen controls also require the single-pass PDFs in `runs/single-pass-dec07`. Use the corresponding directories from your reference build or reproduce the reference series under these names. The screen and presentation scripts require an installed Google Chrome; `uv` supplies their pinned Python dependencies.

```sh
uv run --script calibrate.py runs/reference-pilot-dec07 runs/single-pass-dec07 runs/calibration.csv
uv run --script redraw.py runs/reference-pilot-dec07 runs/redraw.csv
uv run --script placement.py runs/reference-pilot-dec07 runs/placement.csv
uv run --script screen_trials.py runs/live
python3 analyse_screen.py runs/live runs/live-summary
uv run --script screen_trials.py runs/shipping --mode full --shipping
uv run --script screen_trials.py runs/host-defaults --mode full --host-defaults
uv run --script screen_trials.py runs/repeat --sentinels --seed 20261209
uv run --script screen_trials.py runs/warm --sentinels --warm --seed 20261210
uv run --script screen_trials.py runs/burst --sentinels --burst --seed 20261211
uv run --script screen_controls.py runs/reference-pilot-dec07 runs/controls
uv run --script presentation.py runs/reference-pilot-dec07 runs/presentation
uv run --script fragment_trials.py runs/fragments
uv run --script mixed_sequences.py runs/fragments/fragments.csv runs/sequences
TDOM_MAX_CHECKPOINTS=8 node tail_restart.mjs runs/tail-restart
```

For the four intentionally smaller live blocks, use `analyse_screen.py --partial` with the appropriate input and output directory. The full series requires all 120 distinct assignments. A timeout is retained as an unreached endpoint. A failed request or setup remains a failed assigned trial.
