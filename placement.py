# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.3.5"]
# ///
"""Measure stale pixels after placing the same resized photograph at two origins."""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from calibrate import pages
from prepare import DOCS


def first_photo(pdf,temp,name):
    # pdftohtml writes extracted images beside its output prefix.
    prefix=temp/name
    subprocess.run(["pdftohtml","-xml","-zoom","2",pdf,prefix],stdout=subprocess.DEVNULL,check=True)
    for page in ET.parse(str(prefix)+".xml").findall(".//page"):
        for img in page.findall("image"):
            return (int(page.get("number")),*(int(img.get(k)) for k in ("left","top","width","height")))
    raise ValueError("Missing photograph")


def main():
    refs,out=map(Path,sys.argv[1:])
    with out.open("x",newline="") as f,tempfile.TemporaryDirectory() as t:
        root=Path(t)
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["document","placement","old_page","old_x","old_y","new_page","new_x","new_y",
                    "common_page_wrong_pixels","extra_old_pages","missing_new_pages","target_region_wrong_pixels"])
        for doc in sorted(DOCS):
            old=refs/(doc+"-original")/(doc+".pdf")
            new=refs/(doc+"-layout")/(doc+".pdf")
            p,x,y,width,height=first_photo(old,root,doc+"-old")
            q,a,b,c,d=first_photo(new,root,doc+"-new")
            old_pages=pages(old,root/(doc+"-before"))
            new_pages=pages(new,root/(doc+"-after"))
            patch=new_pages[q][b:b+d,a:a+c]
            for mode,destination,left,top in (("cached-origin",p,x,y),("reference-origin",q,a,b)):
                state={i:img.copy() for i,img in old_pages.items()}
                state[p][y:y+height,x:x+width]=255
                if destination not in state:
                    state[destination]=np.full_like(new_pages[destination],255)
                state[destination][top:top+d,left:left+c]=patch
                common=state.keys()&new_pages.keys()
                wrong=sum(int(np.any(state[i]!=new_pages[i],axis=2).sum()) for i in common)
                target=int(np.any(state[q][b:b+d,a:a+c]!=patch,axis=2).sum()) if q in state else c*d
                w.writerow([doc,mode,p,x,y,q,a,b,wrong,len(state.keys()-new_pages.keys()),
                            len(new_pages.keys()-state.keys()),target])

if __name__=="__main__":
    main()
