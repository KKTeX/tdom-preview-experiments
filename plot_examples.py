# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib==3.10.7"]
# ///
"""Show four actual, coordinate-matched crops from one formula edit."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parent/"results"
examples=root/"examples"
panels=[("full-before","Before the edit"),("full-reference","Independent reference"),
        ("full-last","Full, final sample"),("no-canonical-last","No canonical, final sample")]
fig,axes=plt.subplots(2,2,figsize=(7,2.8))
for ax,(file,label) in zip(axes.flat,panels):
    image=plt.imread(examples/("1col_boxed-formula-"+file+".png"))
    ax.imshow(image,interpolation="nearest")
    ax.set_title(label,loc="left",fontsize=10)
    ax.axis("off")
fig.tight_layout()
fig.savefig(root/"formula-example.png",dpi=180)
plt.close(fig)
