"""Check recorded data coverage and consistency before publishing the results."""
import csv
import gzip
import json
from pathlib import Path
from prepare import DOCS,EDITS
from analyse_screen import MODES,reduce_case

root=Path(__file__).resolve().parent/"results"
sentinels={"1col_plain":"text","1col_boxed":"formula","2col_plain":"layout","2col_boxed":"formula",
           "mixed_plain":"figure","mixed_boxed":"layout"}


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def main():
    series_names=["live","repeat","warm","burst","shipping"]
    if (root/"host-defaults/screen.csv").exists():
        series_names.append("host-defaults")
    for series in series_names:
        sub=root/series
        with gzip.open(sub/"screen-traces.jsonl.gz","rt") as f:
            raw=[json.loads(line) for line in f]
        rows=read(sub/"screen.csv")
        flags=("full",) if series in ("shipping","host-defaults") else MODES
        expected={(d,e,m) for d in DOCS for e in EDITS for m in flags
                  if series in ("live","shipping","host-defaults") or sentinels[d]==e}
        assert len(raw)==len(rows)==len(expected)
        assert {(r['doc'],r['edit'],r['configuration']) for r in raw}==expected
        for trial,row in zip(raw,rows):
            calculated=reduce_case(trial)
            assert all(str(v)==row[k] for k,v in calculated.items()),(series,row)
            if "frames" not in trial:
                assert row["error"]
                continue
            frames=trial["frames"]
            assert len(frames)>0 and frames[-1]["hi"]>=12000
            assert all(a["lo"]<=a["hi"] for a in frames)
            assert all(a["hi"]<=b["lo"] for a,b in zip(frames,frames[1:]))
        print(series,len(raw),"recorded;",sum(bool(r["error"]) for r in rows),"failed or excluded")
    assert len(read(root/"fragments.csv"))==64
    assert len(read(root/"placement.csv"))==12
    assert len(read(root/"presentation.csv"))==120
    assert len(read(root/"screen-controls.csv"))==48
    assert len(read(root/"redraw.csv"))==54
    if (root/"sequences.csv").exists():
        seq=read(root/"sequences.csv")
        grouped={}
        for r in seq:
            grouped.setdefault((r["layout"],r["sequence"],r["rule"],r["repeat"]),[]).append(r)
        assert len(grouped)==16
        for edits in grouped.values():
            assert [int(r["revision"]) for r in edits]==list(range(1,len(edits)+1))
            assert len(edits)==3 or int(edits[-1]["wrong_pixels"])>0
    if (root/"tail-restart.json").exists():
        tail=json.loads((root/"tail-restart.json").read_text())
        assert {r["document"] for r in tail}=={"mixed_plain","mixed_boxed"}
        for r in tail:
            if "pageMatches" in r:
                assert len(r["pageMatches"])==r["expectedPages"]


if __name__=="__main__":
    main()
