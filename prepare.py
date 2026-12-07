"""Create reproducible edits and build an independent reference PDF with latexmk."""
import argparse
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
EDITS = {
    "text": ("before.tex", "controlled input", "standard input"),
    "formula": ("block.tex", "s=\\sqrt", "A=\\sqrt"),
    "figure": ("assets/geometry.tikz", "line width=0.6pt", "line width=1.2pt"),
    "layout": ("after.tex", "width=\\linewidth", "width=0.5\\linewidth"),
}
DOCS = [p.stem for p in (ROOT / "fixtures").glob("*_*.tex")]

if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("document", choices=sorted(DOCS))
    args.add_argument("edit", choices=EDITS)
    args.add_argument("directory", type=Path, help="New output directory")
    opt = args.parse_args()
    shutil.copytree(ROOT / "fixtures", opt.directory)
    filename, old, new = EDITS[opt.edit]
    target = opt.directory / filename
    source = target.read_text()
    if source.count(old) != 1:
        raise ValueError(f"Expected one edit target in {filename}")
    target.write_text(source.replace(old, new))
    subprocess.run(["latexmk", "-lualatex", "-halt-on-error", "-interaction=nonstopmode",
                    opt.document + ".tex"], cwd=opt.directory, check=True)
