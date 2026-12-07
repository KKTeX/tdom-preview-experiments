# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.3.5"]
# ///
"""Compare reference rasters, direct-pass rasters and stale/displaced controls."""
import argparse
import csv
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from prepare import DOCS, EDITS


def pages(pdf, dest):
    dest.mkdir()
    subprocess.run(["pdftoppm", "-r", "144", str(pdf), str(dest / "p")], check=True)
    result = {}
    for path in dest.glob("p-*.ppm"):
        with path.open("rb") as f:
            assert f.readline().strip() == b"P6"
            w, h = map(int, f.readline().split())
            assert f.readline().strip() == b"255"
            result[int(path.stem.split("-")[1])] = np.frombuffer(f.read(), dtype=np.uint8).reshape(h, w, 3)
        path.unlink()
    assert result
    return result


def difference(a, b):
    return np.abs(a.astype(np.int16) - b).max(axis=2)


def tile_max(diff):
    y, x = (np.arange(0, n, 32) for n in diff.shape)
    sums = np.add.reduceat(np.add.reduceat(diff, y, axis=0), x, axis=1)
    areas = np.outer(np.minimum(32, diff.shape[0] - y), np.minimum(32, diff.shape[1] - x))
    return float((sums / (areas * 255)).max())


def measure(original, reference, positive, writer, doc, edit):
    assert reference.keys() == positive.keys()
    for page in sorted(original.keys() | reference.keys()):
        if page not in original or page not in reference:
            writer.writerow([doc, edit, page, "added" if page in reference else "removed"] + [""] * 9)
            continue
        ref = reference[page]
        diff = difference(ref, original[page])
        ys, xs = np.nonzero(diff)
        pos = tile_max(difference(ref, positive[page]))
        if not len(xs):
            writer.writerow([doc, edit, page, "unchanged"] + [""] * 8 + [pos])
            continue
        x, y, r, b = int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)
        roi = ref[y:b, x:r]
        # Page content translated two pixels right or down against white paper.
        pad = np.pad(ref, ((2, 0), (2, 0), (0, 0)), constant_values=255)
        shifted = [pad[y+2:b+2, x:r], pad[y:b, x+2:r+2]]
        errors = [float(difference(roi, other).mean()/255) for other in shifted]
        writer.writerow([doc, edit, page, "changed", f"{x} {y} {r} {b}", len(xs),
                         float(diff[y:b, x:r].mean()/255), tile_max(diff), *errors,
                         float(difference(roi, positive[page][y:b, x:r]).mean()/255),
                         f"{ref.shape[1]} {ref.shape[0]}", pos])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pilot", "single", "csv"):
        parser.add_argument(name, type=Path)
    opt = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary, opt.csv.open("x", newline="") as f:
        root = Path(temporary)
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["document","edit","page","status","bounds_xyxy_exclusive","changed_pixels",
                         "stale_region_error","stale_max_tile_error","shift_right_region_error",
                         "shift_down_region_error","positive_region_error","page_size_px","positive_max_tile_error"])
        for doc in sorted(DOCS):
            before = pages(opt.pilot / (doc+"-original") / (doc+".pdf"), root / doc)
            for edit in EDITS:
                case = doc+"-"+edit
                pdf = Path(case) / (doc+".pdf")
                reference = pages(opt.pilot / pdf, root / (case+"-ref"))
                positive = pages(opt.single / pdf, root / (case+"-pos"))
                measure(before, reference, positive, writer, doc, edit)


if __name__ == "__main__":
    main()
