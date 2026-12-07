"""Re-score saved screenshots' error statistics against independent positive and negative controls."""
import csv
import gzip
import json
import sys
from pathlib import Path
from analyse_screen import reduce_case


def main():
    root=Path(sys.argv[1])
    controls={}
    with (root/"screen-controls.csv").open() as f:
        for row in csv.DictReader(f):
            controls[row["document"],row["edit"],row["pass"]]=row
    with (root/"sensitivity.csv").open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["series","document","edit","configuration","criterion","calibrated","stable_local_ms","stable_global_ms"])
        series_list=["live","repeat","warm","burst","shipping"]
        if (root/"host-defaults/screen-traces.jsonl.gz").exists():
            series_list.append("host-defaults")
        for series in series_list:
            with gzip.open(root/series/"screen-traces.jsonl.gz","rt") as z:
                for line in z:
                    r=json.loads(line)
                    if "error" in r:
                        continue
                    k=(r["doc"],r["edit"])
                    cal=controls[k+("calibration",)]
                    valid=controls[k+("validation",)]
                    for criterion,margin in (("independent controls",0),("one RGB level added",1/255)):
                        lt=max(r["local_tol"],float(cal["local_error"]))+margin
                        gt=max(r["global_tol"],float(cal["global_error"]))+margin
                        ok=(float(valid["local_error"])<=lt and float(valid["global_error"])<=gt and
                            min(float(valid[c]) for c in ("old_error","right_error","down_error"))>lt and
                            (valid["old_tile_error"]=="" or float(valid["old_tile_error"])>gt))
                        row=reduce_case({**r,"local_tol":lt,"global_tol":gt,"valid_control":ok})
                        w.writerow([series,*k,r["configuration"],criterion,int(ok),row.get("stable_local_ms",""),row.get("stable_global_ms","")])

if __name__=="__main__":
    main()
