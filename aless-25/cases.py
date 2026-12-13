"""Cases, reference builds and the location of the three identical passages."""
import json, subprocess, hashlib
from pathlib import Path
import pymupdf as fitz
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
INPUT=HERE/'inputs'
RUN=ROOT/'runs/aless-25'
REF=RUN/'reference'
POSITIONS={'start':1,'middle':13,'end':25}
OPERATIONS=('word','math','math-inline','image','paste','delete')

def sources(op,pos):
    stem='paste' if op=='delete' else op
    edited=stem if pos=='middle' and stem!='word' else f'{stem}-{pos}'
    return (edited,'base') if op=='delete' else ('base',edited)

def splice(a,b):
    start=0
    while start<min(len(a),len(b)) and a[start]==b[start]:start+=1
    i,j=len(a),len(b)
    while i>start and j>start and a[i-1]==b[j-1]:i-=1;j-=1
    assert a[:start]+b[start:j]+a[i:]==b
    return start,i,b[start:j]

def location(doc, phrase,idx):
    places=[(p.number+1,list(r)) for p in doc for r in p.search_for(phrase) if phrase != "The reading" or r.x0 < 65]
    assert len(places)==3,(phrase,places)
    return places[idx]

def make_manifest():
    records=[]
    for op in OPERATIONS:
        for idx,(pos,page) in enumerate(POSITIONS.items()):
            a,b=sources(op,pos)
            data=[(INPUT/(name+'.tex')).read_text() for name in (a,b)]
            start,end,new=splice(*data)
            pair=[]
            for name in (a,b):
                with fitz.open(REF/(name+'.pdf')) as pdf:
                    pair.append(dict(source=name,pages=len(pdf),downstream=location(pdf,'Downstream observations begin',idx),
                                     formula=location(pdf,'d =',idx),following_math=location(pdf,'The reading',idx),
                                     sha256=hashlib.sha256((INPUT/(name+'.tex')).read_bytes()).hexdigest()))
            rec=dict(op=op,position=pos,page=page,old=pair[0],new=pair[1],offset=start,end=end,insert=new)
            if op in ('paste','delete'):
                assert sorted([r['downstream'][0] for r in pair])==[page,page+1]
            records.append(rec)
    (HERE/'reference-cases.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':make_manifest()
