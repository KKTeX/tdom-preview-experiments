# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.3.5"]
# ///
"""Test the fixed adaptive rule against a development-selected rule on unseen edit sequences."""
import csv
import random
import shutil
import statistics
import sys
from pathlib import Path
from fragment_trials import ROOT,render,run_strategy

SEQUENCES={
    "A":[("This document","This Document"),("numerical values","numerical examples"),("controlled","supervised")],
    "B":[("a photograph","one photograph"),("preview systems","preview editors"),("illustrative input data","hypothetical data")],
}


def main():
    data,out=map(Path,sys.argv[1:])
    out.mkdir(parents=True,exist_ok=False)
    with data.open() as f:
        rows=list(csv.DictReader(f))
    candidates=[]
    for rule in ("paragraph","line","bounded-then-validate"):
        dev=[r for r in rows if r["split"]=="development" and r["rule"]==rule]
        if dev and all(r["wrong_pixels"]=="0" for r in dev):
            candidates.append((statistics.mean(float(r["final_buffer_ms"]) for r in dev),rule))
    fixed=min(candidates)[1]
    paragraph=next(s for s in (ROOT/"fixtures/before.tex").read_text().splitlines() if s.startswith("This document"))
    references={}
    for layout in ("one","two"):
        for seq,edits in SEQUENCES.items():
            work=out/("refs-"+layout+"-"+seq)
            shutil.copytree(ROOT/"fixtures",work)
            source=paragraph
            refs=[render(work,layout,source,"r0")]
            for i,(old,new) in enumerate(edits,1):
                assert source.count(old)==1
                source=source.replace(old,new)
                refs.append(render(work,layout,source,"r"+str(i)))
            references[layout,seq]=refs
    jobs=[(layout,seq,rule,rep) for layout in ("one","two") for seq in SEQUENCES for rule in (fixed,"adaptive") for rep in range(2)]
    random.Random(20261212).shuffle(jobs)
    with (out/"sequences.csv").open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["layout","sequence","rule","repeat","revision","old","new","chosen","first_buffer_ms","final_buffer_ms","escalated","wrong_pixels","initial_wrong_pixels"])
        for layout,seq,rule,rep in jobs:
            work=out/(layout+"-"+seq+"-"+rule+"-"+str(rep))
            shutil.copytree(ROOT/"fixtures",work)
            refs=references[layout,seq];source=paragraph
            for i,(old,new) in enumerate(SEQUENCES[seq],1):
                source=source.replace(old,new)
                chosen=("bounded-then-validate" if len(old)==len(new) else "paragraph") if rule=="adaptive" else rule
                first,last,esc,wrong,early=run_strategy(work,layout,source,refs[i-1],refs[i],chosen)
                w.writerow([layout,seq,rule,rep,i,old,new,chosen,round(first,1),round(last,1),int(esc),wrong,early]);f.flush()
                if wrong:
                    # A wrong final state cannot be replaced with an oracle for the next edit.
                    break

if __name__=="__main__":
    main()
