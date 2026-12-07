"""Time fresh, sequential reference builds and compare their rendered pages."""
import csv
import hashlib
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path
from prepare import DOCS, EDITS, ROOT

def build(document, edit, directory):
    shutil.copytree(ROOT / "fixtures", directory)
    if edit != "original":
        name, old, new = EDITS[edit]
        path = directory / name
        source = path.read_text()
        if source.count(old) != 1:
            raise ValueError(name)
        path.write_text(source.replace(old, new))
    with (directory / "build.txt").open("w") as log:
        start = time.perf_counter_ns()
        subprocess.run(["latexmk", "-lualatex", "-halt-on-error", "-interaction=nonstopmode",
                        document + ".tex"], cwd=directory, stdout=log, stderr=subprocess.STDOUT, check=True)
        elapsed = (time.perf_counter_ns() - start) / 1e6
    return elapsed, rendered_pages(document, directory)

def rendered_pages(document, directory):
    subprocess.run(["pdftoppm", "-r", "144", document + ".pdf", "page"], cwd=directory, check=True)
    digests = {}
    for page in sorted(directory.glob("page-*.ppm")):
        digests[int(page.stem.split("-")[1])] = hashlib.sha256(page.read_bytes()).digest()
        page.unlink()
    if not digests:
        raise ValueError("No rendered pages")
    return digests

def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    originals = {}
    for doc in sorted(DOCS):
        _, originals[doc] = build(doc, "original", out / (doc + "-original"))
    cases = [(doc, edit) for doc in sorted(DOCS) for edit in EDITS]
    random.Random(20261207).shuffle(cases)
    with (out / "pilot.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["document", "edit", "fresh_build_ms", "pages_before", "pages_after", "changed_pages"])
        for doc, edit in cases:
            elapsed, pages = build(doc, edit, out / (doc + "-" + edit))
            before = originals[doc]
            changed = [str(i) for i in sorted(before.keys() | pages.keys()) if before.get(i) != pages.get(i)]
            writer.writerow([doc, edit, round(elapsed, 1), len(before), len(pages), " ".join(changed)])
            stream.flush()

if __name__ == "__main__":
    main()
