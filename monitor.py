"""Record memory pressure and count the forked TeX descendants of this server on macOS."""
import csv
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

def sample(root):
    raw=subprocess.check_output(["ps","-axo","pid=,ppid=,rss=,comm="],text=True)
    processes=[line.split(None,3) for line in raw.splitlines()]
    tree={root}
    while True:
        children={int(pid) for pid,parent,_,_ in processes if int(parent) in tree}
        if children<=tree:
            break
        tree.update(children)
    local=[row for row in processes if int(row[0]) in tree]
    def tex(row):
        return Path(row[3]).name in {"lualatex","luahbtex","luatex"}
    total=sum(tex(row) for row in processes)
    return sum(tex(row) for row in local),total,sum(int(row[2]) for row in local)

def main():
    directory=Path(sys.argv[1])
    owner=directory/"engine-work/.tdom-owner"
    pid=int(owner.read_text())
    with (directory/"pressure.csv").open("x",newline="") as stream:
        w=csv.writer(stream,lineterminator="\n")
        w.writerow(("unix_s","owned_tex","system_tex","owned_tree_rss_kib","memory_free_pct"))
        while True:
            try:
                os.kill(pid,0)
            except ProcessLookupError:
                break
            ours,system,rss=sample(pid)
            report=subprocess.check_output(["memory_pressure","-Q"],text=True)
            free=int(re.search(r"free percentage: (\d+)%",report).group(1))
            w.writerow((round(time.time(),2),ours,system,rss,free));stream.flush()
            if ours>=30 or rss>=8*1024**2 or free<=10:
                (directory/"resource-stop.txt").write_text(f"own TeX {ours}, own RSS {rss} KiB, free {free}%\n")
                os.kill(pid,signal.SIGTERM)
                return
            time.sleep(2)

if __name__=="__main__":
    main()
