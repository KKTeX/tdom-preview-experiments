# Reproducing the LaTeX preview comparison

This snapshot covers **537 distinct trials** on a simulated photometry manuscript. The figures and observations in the paper are synthetic. The measured preview timings are real. The three comparison arms use the same local engine and viewer as TDOM. These are experimental implementations, not benchmarks of hosted texlode or of the TeXpresso executable.

## Get the exact inputs

- [25-page manuscript](../paper/sky25.tex) · [reference PDF](../paper/sky25.pdf) · [all sources, TikZ diagrams and simulated PNG images](../paper/)
- [Edit manifest](../design.json) · [537 trial records](../no-wait/results/trials.csv) · [display-math tolerance analysis](../no-wait/results/math-tolerance.csv) · [capture archive](observations.zip)
- [Scoring and measurement protocol](../PROTOCOL.md) · [engine at the tested commit](https://github.com/Fermion-company/tdom-engine/tree/a3ffef9593b7dbfd6c5fe7098d0c25dafc153a64)

For a fixed dataset download, use the **v1** tag (aless-sky-v1). GitHub source archives include the manuscripts, data and analysis code. For engine runs use the recursive clone below, as source archives omit Git submodules.

    git clone --branch aless-sky-v1 --recurse-submodules https://github.com/KKTeX/tdom-preview-experiments.git
    cd tdom-preview-experiments
    python3 aless-sky/reproduction/verify.py > summary.csv

The last command uses only the Python standard library (3.11+). It checks all source file digests and edits, verifies archived screenshots, recalculates first, stable and exact times, typing prefixes, peak RSS and tolerance results, and prints per-position and pooled statistics. Do not run Python with -O. Times are milliseconds. Quartiles are inclusive, with linear interpolation. Paper tables round only at display time.

To read the test manuscript, keep the assets together. From the repository root:

    mkdir -p build
    (cd aless-sky/paper && lualatex -no-shell-escape -halt-on-error -output-directory=../../build sky25.tex)

Replace sky25.tex with any of the 31 sky*.tex files. The paper uses pre-rendered TikZ PDFs. To regenerate the plots and images optionally run figures.py in a separate working copy with runs/sky/work created. The original generator is paper.py and design.py generates the edits. The deposited files are authoritative. In design.json apply insert in place of [offset,end) in old.source.tex to obtain new.source.tex. The 29 directed edits reuse files for paste/delete. No outside image downloads are needed.

| Experiment | op or subset | Pages edited | Trials |
|---|---|---|---:|
|1|word, 25 pages|1, 13, 25|60|
|2|math, four main arms|1, 13, 25|60|
|3|math-inline|1, 13, 25|60|
|4|image|1, 13, 25|60|
|5|paste|1, 13, 25|60|
|6|delete, reverse of paste|1, 13, 25|60|
|7|cell|3, 13, 25|36|
|8|row|3, 13, 25|36|
|9|burst|13|12|
|10|word on page 1, lengths 1, 5, 25, 100, 500|1|48 new + 12 from experiment 1|
|11|math, three paired arms|1, 13, 25|45|

## Interpret and recheck the measurements

TDOM uses TDOM_OWED_QUIET_MS=0, an unchanged initial four-page selection and at most eight saved states. The usual 300 ms pause limits work while typing. After observing its influence, only the 123 TDOM trials were repeated. The 414 other trials are retained. The two measurement periods were separate. No earlier TDOM timings enter these summaries. The 25-page length group uses repetitions 1–3, not a new measurement. The display-math change shifts the following line in this manuscript.

- **first** is the first observed change. For paste one visible added paragraph suffices. For delete all 20 must be absent. For typing it is the complete edit after the last acceptance.
- **stable** requires all tracked objects on their correct pages within one pixel on each axis with no subsequent observed reversal. The 25-page tests track the new text, formula and following line or paragraph, image and following paragraph, pasted paragraphs and following paragraph, remaining text after deletion, or table entry and following heading as appropriate.
- **exact** requires sustained pixel equality of the two visible page slots with the independent reference. This does not test off-screen pages. All three endpoints use capture end relative to acceptance. The corresponding *_lo fields use the preceding capture start, clipped at zero. These are observation brackets, not statistical confidence intervals. The long capture gap at 500 pages matters for TDOM.
- **arm** is tdom, paragraph (overlay then full build), restart (saved boundary to EOF), full-build, or paired-old/local/hold (matched formula patch). The paired conditions are separate from native TDOM. **prefixes** lists distinct partial lengths observed before acceptance of the final key. **peak_combined_mib** is peak summed engine and viewer process-tree RSS, which can count shared pages repeatedly.
- observations.zip contains original PNGs keyed by SHA-256, reference screens, prefix templates, timing and RSS records relative to acceptance, and measured landmarks. Each frame stores start, end, PNG digest. Landmark entries store visible, correct, prefix, and detected objects with offsets [page, x, y]. Positive y is down. An empty detection is distinct from a measured displacement. Paths, unrelated process logs and clock dates are not needed for timing analysis. Two manually checked table screenshots are identified in reviewed.json.

## Re-run recognition from pixels

Use Python 3.13 with TeX Live 2026 (LuaLaTeX) and the dependencies below. This is an offline test once the dependencies are installed. It compiles every pre/post manuscript, verifies page counts, and checks all 144 case/image records against the actual PNGs. No preview server is started.

    python3 -m venv .venv
    .venv/bin/python -m pip install -r aless-sky/reproduction/requirements.txt
    .venv/bin/python aless-sky/reproduction/reproduce.py images

## Collect fresh observations (optional)

This is a separate, resource-intensive procedure. The original setup was a 16 GB M4 MacBook Air, macOS 27.2.1, Chrome 158.0.8127.109, TeX Live 2026, Node 24 and Poppler (pdftocairo). The harness requires a Mac laptop with the lid open, Chrome installed, the pinned engine and a clean clone. Check the engine's machine-safety instructions before use. Use a suitable dedicated test machine, with no other engine process. The guarded runner serializes the conditions, limits saved states to eight, monitors memory, temperature and process counts and stops on resource limits. It will not overwrite an existing runs/sky directory.

    .venv/bin/python aless-sky/reproduction/reproduce.py live

This entry point runs the reference builders, the comparator blocks and the three zero-delay blocks, then scores new captures under runs/sky/rescore. It does not need earlier 300 ms data. It reuses the collection and scoring modules with a fresh schedule across blocks. It does not recreate historical wall-clock conditions. Inspect reference mismatches, template warnings and timeouts before interpreting a new run. Different software, load and rendering can change the values.
