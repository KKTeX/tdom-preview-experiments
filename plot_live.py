# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib==3.10.7"]
# ///
"""Plot the fraction of all assigned cases attaining each stable screenshot endpoint."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT=Path(__file__).resolve().parent/"results"
GROUPS=[("full","Full","#204f85"),("no-provisional","Wait for local patch","#73973f"),
        ("no-patch","Patch suppressed","#9b5a99"),("no-canonical","Canonical suppressed","#bb5533"),
        ("canonical-only","Canonical surface only","#4f595e")]


def main():
    with (ROOT/"live/screen.csv").open() as f:
        rows=list(csv.DictReader(f))
    fig,axes=plt.subplots(1,2,figsize=(9.5,3.9),sharey=True)
    for ax,(key,title) in zip(axes,[("stable_local_ms","Edited region"),("stable_global_ms","Whole document")]):
        for mode,name,color in GROUPS:
            cases=[r for r in rows if r["configuration"]==mode]
            assert len(cases)==24
            times=sorted(float(r[key])/1000 for r in cases if not r["error"] and r[key])
            upper=max([12.5]+times)
            x=[0]+times+[upper]
            y=[0]+[i/24 for i in range(1,len(times)+1)]+[len(times)/24]
            ax.step(x,y,where="post",color=color,label=name,linewidth=2,alpha=.9)
        ax.set_title(title,loc="left",fontweight="bold")
        ax.set(xlim=(0,12.5),ylim=(-.025,1.03),xlabel="Seconds from edit dispatch")
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(axis="y",alpha=.25)
        ax.spines[["top","right"]].set_visible(False)
    axes[0].set_ylabel("Share of all 24 cases")
    fig.legend(*axes[0].get_legend_handles_labels(),loc="lower center",ncol=3,frameon=False,fontsize=9)
    fig.subplots_adjust(bottom=.31,wspace=.15,left=.09,right=.99,top=.9)
    fig.savefig(ROOT/"screen-agreement.png",dpi=180)
    plt.close(fig)

if __name__=="__main__":
    main()
