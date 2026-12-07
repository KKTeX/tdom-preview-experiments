"""Measure one direct LuaLaTeX pass after an edit with pre-edit auxiliary files."""
import csv
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path
from prepare import DOCS, EDITS
from pilot import rendered_pages

def main():
    pilot = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=False)
    cases = [(doc, edit) for doc in sorted(DOCS) for edit in EDITS]
    random.Random(20261208).shuffle(cases)
    with (out / "single-pass.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["document", "edit", "single_pass_ms", "matches_converged_pages"])
        for doc, edit in cases:
            directory = out / (doc + "-" + edit)
            shutil.copytree(pilot / (doc + "-original"), directory)
            name = EDITS[edit][0]
            shutil.copyfile(pilot / (doc + "-" + edit) / name, directory / name)
            with (directory / "timed-pass.txt").open("w") as log:
                start = time.perf_counter_ns()
                subprocess.run(["lualatex", "-halt-on-error", "-interaction=nonstopmode", doc + ".tex"],
                               cwd=directory, stdout=log, stderr=subprocess.STDOUT, check=True)
                elapsed = (time.perf_counter_ns() - start) / 1e6
            actual = rendered_pages(doc, directory)
            reference = rendered_pages(doc, pilot / (doc + "-" + edit))
            writer.writerow([doc, edit, round(elapsed, 1), int(actual == reference)])
            stream.flush()

if __name__ == "__main__":
    main()
