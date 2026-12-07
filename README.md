# TDOMの三段階プレビューの評価

即描き（仮表示）、パッチ（局所組版結果の差し替え）、正規版（全文を組版した確定表示）の寄与を、同じ編集を再生する除去実験で調べる。

- [実験計画](PLAN.md)
- [英文LaTeX試験文書と共有素材](fixtures/)
- [編集ケース生成・基準PDF作成スクリプト](prepare.py)
- [評価対象エンジン](engine) はGitサブモジュールで版を固定した。取得には git clone --recurse-submodules を用いる。

Python 3、TeX Live、LuaLaTeX、latexmkを使用する。例えば以下のコマンドは、一段組文書の数式を編集し、編集後の基準PDFを新規ディレクトリに生成する。

    python3 prepare.py 1col_plain formula runs/formula-01

出力は runs/formula-01/1col_plain.pdf。引数 --help で文書と編集の一覧を表示できる。元の入力は fixtures に保持する。写真の出典とライセンスは fixtures/assets/image-source.json に記録した。
