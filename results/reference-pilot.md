# Reference-output pilot / 基準出力の予備測定

## English

We tested whether each planned edit produced a visible change in the independently compiled reference and measured the cost of producing that reference. Six English article fixtures crossed three layouts (one column, two columns, or both) with a boxed or unboxed mathematical passage. Each fixture received four independent edits: a word replacement, a mathematical symbol replacement, a TikZ stroke-width change, and a reduction of the photograph width from the full line width to half. Every trial started from the original source.

For each fixture we built the original to convergence with latexmk. For each edited source we timed a separate latexmk build in a new directory without auxiliary files, from process launch to exit. In a second series we restored the original build directory and its settled auxiliary files, applied the same edit, and timed one direct LuaLaTeX invocation. We randomized case order separately for the two series using fixed seeds. Runs were sequential, with one observation per case per series. We did not flush OS caches.

We rendered each PDF to RGB at 144 dpi with pdftoppm outside the timed interval. We compared the SHA-256 digests of the corresponding PPM pages. An added or removed page counted as changed. We used the same comparison to check whether one direct pass reproduced the fully compiled edited reference. Page identity at this resolution is a check of the reference fixture. It does not measure what appeared in the preview or when.

## 日本語

予定した編集によって基準PDFのどのページが変わるかを確認し、その生成時間を測った。一段組、二段組、両者の混在のそれぞれについて、数式を含む段落に枠がある文書とない文書を用意した。各文書の原稿に、本文の単語置換、数式の記号置換、TikZの線幅変更、写真幅の半減を個別に適用した。

各文書の編集前の基準PDFをlatexmkで作成した。次に、補助ファイルのない新規ディレクトリで、編集後の原稿をlatexmkで参照が確定するまで組版し、プロセスの起動から終了までを測った。別系列では、編集前の補助ファイルを復元して同じ編集を施し、LuaLaTeXを直接1回実行する時間を測った。各系列でケースの順序を固定乱数種で並べ替え、各ケースを1回ずつ逐次実行した。OSのキャッシュは通常の状態で使用した。

計時後に各PDFを144 dpiのRGB画像に変換し、対応するページのPPMのSHA-256を比較した。ページの追加・削除も変化に含めた。同じ方法で、単回実行の結果と編集後の確定出力との一致も調べた。プレビュー画面への反映時間と表示精度は別途測定する。

## Environment / 実行環境

2026-12-07 · 13-inch MacBook Air (2025), Apple M4, 16 GB · macOS 27.2.1 (26B131) · LuaHBTeX 1.24.0 (TeX Live 2026), latexmk 4.90, Poppler 26.04.0, Python 3.13.7. Fixture revision: `0f9eb5c0503d7b162b3be6d6dde7fa7577329ab3`. Engine pin for the planned comparison: `ca21f5737390631fbf1c529bfe4bff60e6c637a0`. The reference-build pilot ran independently of the engine.

## Findings / 観察結果

All 24 edits changed at least one rendered page. A mathematical symbol changed page 1 alone in all six fixtures. In the two mixed-layout fixtures the edited TikZ file was included twice, and changing its line width changed pages 1 and 4. Reducing the photograph width reduced the page count in three cases: one-column boxed (3 to 2), two-column plain (2 to 1), and mixed boxed (6 to 5). In the last case, pages 2–6 changed, including the deleted final page. These three cases provide concrete tests of stale downstream layout. The boxed two-column fixture occupied a single page before and after every edit, so that fixture cannot test cross-page propagation.

全24ケースで少なくとも1ページが変化した。数式の記号置換では6文書とも1ページ目だけが変わった。一方、段組混在の2文書は同じTikZソースを2箇所で読み込むため、線幅を変えると1・4ページ目の両方が変わった。写真幅を半減すると、一段組・枠ありでは3ページから2ページ、二段組・枠なしでは2ページから1ページ、混在・枠ありでは6ページから5ページになった。最後のケースでは、消えた最終ページを含む2〜6ページ目が評価対象になる。二段組・枠ありは全編集の前後とも1ページに収まり、ページをまたぐ波及の評価には使えない。

Case-level data in execution order: [fresh builds](pilot.csv) and [direct passes](single-pass.csv). Each latency is one observation on the test machine.

| Measurement / 測定項目 | Median across 24 cases (range) / ケース間中央値（範囲） |
|---|---:|
| Fresh build to convergence / 新規の確定ビルド | 3.37 s (3.02–4.34 s) |
| One LuaLaTeX pass using pre-edit auxiliaries / 編集前の補助ファイルを使った単回実行 | 1.76 s (1.65–2.23 s) |

The direct pass matched every reference page in 24/24 cases at 144 dpi. These timings exclude preview presentation and do not establish the effect of removing any TDOM stage.

単回実行の全ページが144 dpiで確定出力と一致したのは24/24ケースだった。計時の終点は組版プロセスの終了であり、TDOMの各段階がプレビューに与える効果は未測定である。
