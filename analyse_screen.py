"""Reduce screen samples without imputing an observed time for any timeout."""
import argparse
import csv
import gzip
import json
import statistics
from pathlib import Path
from prepare import DOCS,EDITS

MODES=("full","no-provisional","no-patch","no-canonical","canonical-only")


def stable(frames,mask):
    if not mask[-1]:
        return ""
    i=len(mask)-1
    while i and mask[i-1]:
        i-=1
    return frames[i]["hi"]


def reduce_case(r):
    row=dict(document=r["doc"],edit=r["edit"],configuration=r["configuration"],error=r.get("error",""))
    if row["error"]:
        return row
    count=3 if r.get("burst") else 1
    accepted=r.get("input_events",{}).get("accepted",[])
    if r["code"]!=200 or r["replyRev"]!=r["initial"]+count or (count>1 and
        ([el.get("rev") if el and el.get("code")==200 else None for el in accepted]!=list(range(r["initial"]+1,r["initial"]+count+1)))):
        row["error"]="edit response or source revision invalid"
        return row
    f=r["frames"]
    if r["configuration"]=="no-canonical" and (r["finalRev"]>r["initial"] or
        any(pg["c"] and pg["r"]>r["initial"] for frame in f for pg in frame["state"])):
        row["error"]="post-edit canonical generation or display leaked into no-canonical trial"
        return row
    if r["configuration"]=="canonical-only" and any(not pg["c"] and pg["p"]==r["replyRev"]
        for frame in f for pg in frame["state"]):
        row["error"]="edited provisional display observed in canonical-only trial"
        return row
    loc=[s["local"]<=r["local_tol"] for s in f]
    glob=[a and s["count"]==r["expected_pages"] and s["global_error"]<=r["global_tol"] for a,s in zip(loc,f)]
    if not r["valid_control"]:
        row["error"]="old or shifted reference indistinguishable"
    row.update(policy=r["policy"],frames=len(f),max_sample_gap_ms=round(max(b["hi"]-a["hi"] for a,b in zip(f,f[1:])),1),
               last_sample_ms=f[-1]["hi"],local_tol=r["local_tol"],global_tol=r["global_tol"],
               initial_source_rev=r["initial"],accepted_source_rev=r["replyRev"],last_canonical_rev=r["finalRev"],
               first_local_ms=next((s["hi"] for s,passed in zip(f,loc) if passed),""),
               stable_local_ms=stable(f,loc),stable_global_ms=stable(f,glob),
               unchanged_samples=sum(s["old"]==0 for s in f),
               apparent_local_regressions=sum(x and not y for x,y in zip(loc,loc[1:])),
               last_local_error=f[-1]["local"],last_global_error=f[-1]["global_error"],
               **r["gates"])
    row["last_all_current_canonical"]=int(f[-1]["count"]==r["expected_pages"] and
        all(pg["c"] and pg["r"]==r["replyRev"] for pg in f[-1]["state"]))
    if r.get("burst") and "seen" in r["input_events"]:
        shown={rev for event in r["input_events"]["seen"] for rev in event["revs"]}
        row["intermediate_revisions_seen"]=sum(v in shown for v in range(r["initial"]+1,r["replyRev"]))
    if "stale_fraction" in f[0]:
        for k,start in (("stale_fraction",1),("blank_fraction",0)):
            times=[0]+[frame["hi"] for frame in f]
            values=[start]+[frame[k] for frame in f]
            row[k+"_ms"]=round(sum((b-a)*(v+w)/2 for a,b,v,w in zip(times,times[1:],values,values[1:])),1)
    if "feature" in f[0]:
        def visible(frame):
            gain,loss=frame["feature"]
            return gain is not None and gain>=0.9 and (loss is None or loss>=0.9)
        row["first_feature_ms"]=next((s["hi"] for s in f if visible(s)),"")
    return row


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--partial",action="store_true")
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    records=[json.loads(f.read_text()) for f in sorted(a.source.glob("*.json"))]
    expected={(d,e,m) for d in DOCS for e in EDITS for m in MODES}
    seen={(d["doc"],d["edit"],d["configuration"]) for d in records}
    assert seen<=expected and len(records)==len(seen)
    if not a.partial and seen!=expected:
        raise ValueError(f"Missing {len(expected-seen)} trials")
    rows=[reduce_case(r) for r in records]
    with (a.output/"screen.csv").open("w",newline="") as s:
        w=csv.DictWriter(s,list(dict.fromkeys(k for r in rows for k in r)),lineterminator="\n")
        w.writeheader();w.writerows(rows)
    with gzip.open(a.output/"screen-traces.jsonl.gz","wt") as f:
        for r in records:
            f.write(json.dumps(r,separators=(",",":"))+"\n")
    with (a.output/"paired.csv").open("w",newline="") as s:
        names=["configuration","endpoint","assigned","control_valid","reached","full_and_variant_reached","paired_median_delta_ms","paired_q1_ms","paired_q3_ms","variant_earlier","tie","variant_later"]
        w=csv.writer(s,lineterminator="\n");w.writerow(names)
        by_key={(r["configuration"],r["document"],r["edit"]):r for r in rows}
        for m in MODES:
            assigned=[r for r in rows if r["configuration"]==m]
            for end in ("first_local_ms","stable_local_ms","stable_global_ms"):
                valid=[r for r in assigned if not r["error"]]
                ok=[r for r in valid if r[end]!=""]
                diffs=[]
                for r in ok:
                    base=by_key.get(("full",r["document"],r["edit"]))
                    if base and not base["error"] and base[end]!="":
                        diffs.append(r[end]-base[end])
                quartiles=statistics.quantiles(diffs,n=4,method="inclusive") if len(diffs)>1 else []
                w.writerow([m,end,len(assigned),len(valid),len(ok),len(diffs),
                            round(statistics.median(diffs),1) if diffs else "",
                            round(quartiles[0],1) if quartiles else "",round(quartiles[2],1) if quartiles else "",
                            sum(x<0 for x in diffs),sum(x==0 for x in diffs),sum(x>0 for x in diffs)])

if __name__=="__main__":
    main()
