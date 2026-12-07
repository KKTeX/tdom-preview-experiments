# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.3.5"]
# ///
"""Time real paragraph and bounded-sentence LuaLaTeX jobs under fixed column widths."""
import csv
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from prepare import ROOT

# Development and held-out token pairs are fixed before execution.
EDITS=[("development","controlled input","standard input"),
       ("development","controlled input","Controlled input"),
       ("evaluation","preview systems","preview tools"),
       ("evaluation","preview systems","Preview systems")]
STRATEGIES=("paragraph","line","bounded-then-validate","adaptive")


def render(work,layout,text,stem):
    head="\\documentclass[10pt"+(",twocolumn" if layout=="two" else "")+"]{article}\n"
    source=head+"\\input{preamble.tex}\n\\pagestyle{empty}\n\\begin{document}\n\\noindent "+text+"\n\\end{document}\n"
    (work/(stem+".tex")).write_text(source)
    with (work/(stem+".txt")).open("w") as log:
        subprocess.run(["lualatex","-halt-on-error","-interaction=batchmode",stem+".tex"],cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True)
    raw=subprocess.check_output(["pdftoppm","-r","144","-f","1","-l","1",stem+".pdf"],cwd=work)
    magic,wh,maxval,data=raw.split(b"\n",3)
    w,h=map(int,wh.split());assert magic==b"P6" and maxval==b"255"
    return np.frombuffer(data,np.uint8).reshape(h,w,3)


def inks(image):
    ink=(image.min(axis=2)<245).any(axis=1)
    ys=np.flatnonzero(ink);assert ys.size
    breaks=np.flatnonzero(np.diff(ys)>1)+1
    return [(int(g[0]),int(g[-1]+1)) for g in np.split(ys,breaks)]


def run_strategy(work,layout,source,old,reference,strategy):
    start=time.perf_counter_ns()
    if strategy=="bounded-then-validate":
        sentence=source.split(". ",1)[0]+"."
        limited=render(work,layout,sentence,"bounded")
        # Use complete lines before the potentially truncated last sentence line.
        lines=inks(limited)
        bottom=lines[max(0,len(lines)-2)][1]+1
        screen=old.copy();screen[:bottom]=limited[:bottom]
        first=(time.perf_counter_ns()-start)/1e6
        initial_screen=screen.copy()
        whole=render(work,layout,source,"paragraph")
        mismatch=bool(np.any(screen!=whole))
        if mismatch:
            screen[:]=whole
    else:
        whole=render(work,layout,source,"paragraph")
        screen=old.copy()
        if strategy=="line":
            floor=inks(whole)[0][1]+1
            screen[:floor]=whole[:floor]
        else:
            screen[:]=whole
        first=(time.perf_counter_ns()-start)/1e6
        initial_screen=screen
        mismatch=False
    elapsed=(time.perf_counter_ns()-start)/1e6
    wrong=int(np.any(screen!=reference,axis=2).sum())
    return first,elapsed,mismatch,wrong,int(np.any(initial_screen!=reference,axis=2).sum())


def main():
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
    paragraph=next(s for s in (ROOT/"fixtures/before.tex").read_text().splitlines() if s.startswith("This document"))
    jobs=[(layout,split,a,b,strategy,i) for layout in ("one","two") for split,a,b in EDITS
          for strategy in STRATEGIES for i in range(2)]
    random.Random(20261208).shuffle(jobs)
    refs={}
    for layout in ("one","two"):
        d=out/("reference-"+layout)
        shutil.copytree(ROOT/"fixtures",d)
        refs[layout,"old"]=render(d,layout,paragraph,"old")
        for _,a,b in EDITS:
            refs[layout,b]=render(d,layout,paragraph.replace(a,b),"ref"+str(len(refs)))
    with (out/"fragments.csv").open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["layout","split","before","after","rule","chosen","repeat","first_buffer_ms","final_buffer_ms","escalated","wrong_pixels","initial_wrong_pixels"])
        for n,(layout,split,a,b,rule,i) in enumerate(jobs):
            d=out/str(n)
            shutil.copytree(ROOT/"fixtures",d)
            # Predefined rule, independent of the measured output.
            chosen=("bounded-then-validate" if len(a)==len(b) else "paragraph") if rule=="adaptive" else rule
            first,last,esc,wrong,early_wrong=run_strategy(d,layout,paragraph.replace(a,b),refs[layout,"old"],refs[layout,b],chosen)
            w.writerow([layout,split,a,b,rule,chosen,i,round(first,1),round(last,1),int(esc),wrong,early_wrong])
            f.flush()
            shutil.rmtree(d)   # this trial's newly created scratch directory only

if __name__=="__main__":
    main()
