# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy==2.3.5"]
# ///
"""Paired drawing-scope experiment on the typeset opening paragraph of each fixture."""
import csv
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from calibrate import pages
from prepare import DOCS


def paragraph(pdf, phrase):
    xml=ET.fromstring(subprocess.check_output(["pdftotext","-bbox-layout",pdf,"-"]))
    for i,page in enumerate(xml.findall(".//{*}page"),1):
        for block in page.findall(".//{*}block"):
            found=[]
            for line in block.findall("{*}line"):
                words=[w.text or "" for w in line.findall("{*}word")]
                if not found and phrase not in " ".join(words):
                    continue
                found.append(tuple(float(line.get(k)) for k in ("xMin","yMin","xMax","yMax")))
                if words and words[-1]=="results.":
                    return i,found
    raise ValueError(f"Could not locate complete input paragraph in {pdf}")


def bounds(lines,shape):
    # An extra two pixels on each edge include raster antialiasing outside the text metrics.
    return (max(0,math.floor(2*min(r[0] for r in lines))-2),
            max(0,math.floor(2*min(r[1] for r in lines))-2),
            min(shape[1],math.ceil(2*max(r[2] for r in lines))+2),
            min(shape[0],math.ceil(2*max(r[3] for r in lines))+2))


def compare(baseline, reference, source, destination):
    page=baseline.copy()
    a,b,c,d=source
    x,y=destination
    h,w=min(d-b,page.shape[0]-y),min(c-a,page.shape[1]-x)
    page[y:y+h,x:x+w]=reference[b:b+h,a:a+w]
    return w*h, int(np.any(page!=reference,axis=2).sum())


def main():
    pilot,out=map(Path,sys.argv[1:])
    with out.open("x",newline="") as stream,tempfile.TemporaryDirectory() as temp:
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow(["document","scope","placement","copied_pixels","remaining_wrong_pixels","pages_in_update","validation_escalated"])
        for doc in sorted(DOCS):
            old=pilot/(doc+"-original")/(doc+".pdf")
            new=pilot/(doc+"-text")/(doc+".pdf")
            p,old_lines=paragraph(old,"controlled input")
            q,new_lines=paragraph(new,"standard input")
            a=pages(old,Path(temp)/(doc+"old"))
            b=pages(new,Path(temp)/(doc+"new"))
            assert a.keys()==b.keys() and p==q
            other=sum(int(np.any(a[i]!=b[i],axis=2).sum()) for i in a if i!=p)
            for scope,n in (("changed-line",1),("line-plus-neighbour",2),("whole-paragraph",len(new_lines))):
                for place in ("old-origin","final-origin"):
                    box=bounds(old_lines[:n]+new_lines[:n],a[p].shape)
                    x,y=box[:2]
                    if place=="old-origin":
                        old_xy=bounds(old_lines[:1],a[p].shape)[:2]
                        new_xy=bounds(new_lines[:1],a[p].shape)[:2]
                        x+=old_xy[0]-new_xy[0]; y+=old_xy[1]-new_xy[1]
                    copied,wrong=compare(a[p],b[p],box,(x,y))
                    writer.writerow([doc,scope,place,copied,wrong+other,1,0])
                    if scope=="line-plus-neighbour" and place=="final-origin":
                        # Validation has access to the settled paragraph. Escalation redraws it once.
                        full=bounds(old_lines+new_lines,a[p].shape)
                        partial=a[p].copy()
                        l,t,r,bottom=box
                        partial[t:bottom,l:r]=b[p][t:bottom,l:r]
                        l,t,r,bottom=full
                        fails=np.any(partial[t:bottom,l:r]!=b[p][t:bottom,l:r])
                        if fails:
                            extra,wrong=compare(partial,b[p],full,full[:2])
                            copied+=extra
                        writer.writerow([doc,"neighbour-with-paragraph-validation",place,copied,wrong+other,1,int(fails)])
            for scope,ids in (("whole-document",list(a)),("page-suffix",list(range(p,len(a)+1)))):
                copied=sum(a[i].shape[0]*a[i].shape[1] for i in ids)
                writer.writerow([doc,scope,"final-origin",copied,0,len(ids),0])


if __name__=="__main__":
    main()
