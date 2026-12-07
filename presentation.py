# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0","numpy==2.3.5","pillow==12.0.0"]
# ///
"""Compare atomic and per-region presentation of independently decoded, verified replacements."""
import base64
import csv
import io
import random
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from prepare import DOCS,EDITS,ROOT
from calibrate import pages


def png(image):
    stream=io.BytesIO()
    Image.fromarray(image).save(stream,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(stream.getvalue()).decode()


def assets(doc,partner,refs,out):
    root=out/(doc+"-"+partner)
    shutil.copytree(ROOT/"fixtures",root)
    for edit in ("formula",partner):
        name,old,new=EDITS[edit]
        p=root/name
        s=p.read_text()
        assert s.count(old)==1
        p.write_text(s.replace(old,new))
    with (root/"build.txt").open("w") as log:
        subprocess.run(["latexmk","-lualatex","-interaction=nonstopmode","-halt-on-error",doc+".tex"],cwd=root,stdout=log,check=True)
    pdf=doc+".pdf"
    joint=pages(root/pdf,root/"combined")
    originals=pages(refs/(doc+"-original")/pdf,root/"initial")
    singles=[pages(refs/(doc+"-"+e)/pdf,root/e) for e in ("formula",partner)]
    # The tested presentation unit is the first physical page.
    old=originals[1]
    expected=joint[1]
    combined=old.copy()
    occupied=np.zeros(old.shape[:2],dtype=bool)
    material=[]
    for raster in singles:
        img=raster[1]
        diff=np.any(old!=img,axis=2)
        y,x=np.nonzero(diff)
        a,b,c,d=int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)
        if occupied[b:d,a:c].any():
            return None
        occupied[b:d,a:c]=True
        combined[b:d,a:c]=img[b:d,a:c]
        material.append(dict(x=a,y=b,url=png(img[b:d,a:c]),pixels=int(diff.sum())))
    if not np.array_equal(combined,expected):
        return None
    return dict(old=png(old),expected=png(expected),material=material)


SCRIPT="""async ({asset,mode})=>{
 const decode=async url=>{const img=new Image();img.src=url;await img.decode();return img;};
 const old=await decode(asset.old), expected=await decode(asset.expected);
 const canvas=document.querySelector('canvas');canvas.width=old.width;canvas.height=old.height;
 const ctx=canvas.getContext('2d',{willReadFrequently:true});
 ctx.drawImage(old,0,0);
 const raf=()=>new Promise(requestAnimationFrame);
 await raf();await raf();
 const frames=[],ready=[],times=[],imgs=[];let painted=0,pending=false;
 const start=performance.now();
 await new Promise((resolve,reject)=>{
   function present(t) {
     pending=false;
     for(let i=0;i<2;i++) if(imgs[i]&&times[i]==null&&(mode==='ready-region'||imgs.filter(Boolean).length===2)) {
       ctx.drawImage(imgs[i],asset.material[i].x,asset.material[i].y);
       times[i]=performance.now()-start;painted++;
     }
     frames.push({t:performance.now()-start,painted});
     if(painted===2) resolve();
   }
   asset.material.forEach((m,i)=>decode(m.url).then(img=>{
     imgs[i]=img;ready[i]=performance.now()-start;
     if(!pending){pending=true;requestAnimationFrame(present);}
   }).catch(reject));
 });
 const actual=ctx.getImageData(0,0,canvas.width,canvas.height).data;
 ctx.drawImage(expected,0,0);
 const target=ctx.getImageData(0,0,canvas.width,canvas.height).data;
 let wrong=0;for(let j=0;j<actual.length;j+=4)
   if(actual[j]!==target[j]||actual[j+1]!==target[j+1]||actual[j+2]!==target[j+2])wrong++;
 return {ready,times,frames,wrong,stale:times.reduce((a,t,i)=>a+t*asset.material[i].pixels,0)};
}"""


def main():
    refs,out=map(Path,sys.argv[1:])
    out.mkdir(parents=True,exist_ok=False)
    prepared={(d,k):assets(d,k,refs,out) for d in sorted(DOCS) for k in ("figure","text")}
    with sync_playwright() as pw,(out/"presentation.csv").open("w",newline="") as f:
        browser=pw.chromium.launch(channel="chrome")
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["document","partner","repeat","policy","eligible","formula_decode_ms","partner_decode_ms",
                    "formula_draw_ms","partner_draw_ms","mixed_frames","stale_pixel_ms","final_wrong_pixels"])
        order=[(d,k,i,m) for d,k in sorted(prepared) for i in range(5) for m in ("atomic-page","ready-region")]
        random.Random(20261208).shuffle(order)
        for d,k,i,m in order:
            if prepared[d,k] is None:
                w.writerow([d,k,i,m,0]+[""]*7)
                continue
            page=browser.new_page()
            page.set_content('<canvas></canvas>')
            r=page.evaluate(SCRIPT,{"asset":prepared[d,k],"mode":m})
            w.writerow([d,k,i,m,1,*r["ready"],*r["times"],sum(x["painted"]==1 for x in r["frames"]),r["stale"],r["wrong"]])
            f.flush()
            page.close()
        browser.close()

if __name__=="__main__":
    main()
