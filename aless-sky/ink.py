"""Locate changed ink, its following line and old-position remnants in a two-page screen."""
import math,re
from functools import lru_cache
import cv2
import numpy as np
import pymupdf
from paper import REF,RUN
W,H=595,842
SX,SY=W/595.276,H/841.89
cv2.setNumThreads(1)

def pixels(path):
    a=cv2.imread(str(path),cv2.IMREAD_GRAYSCALE)
    if a is None or a.shape!=(H,2*W):raise ValueError(str(path))
    return a

def blur(im):
    return cv2.GaussianBlur(im,(5,5),.85)

def rect(box):
    x0,y0,x1,y1=box
    return (int(math.floor(x0*SX)),int(math.floor(y0*SY)),int(math.ceil(x1*SX)),int(math.ceil(y1*SY)))

def locate(doc,n,text):
    candidates=doc[n-1].search_for(text)
    if not candidates:raise ValueError((n,text))
    return list(candidates[0])

def union(boxes):
    return [min(x[0] for x in boxes),min(x[1] for x in boxes),max(x[2] for x in boxes),max(x[3] for x in boxes)]

def build(c,state):
    spec=c[state];base=c['page'];op=c['op']
    path=RUN/'reference-view'/f"{spec['source']}-p{base}.png"
    ref=pixels(path)
    # name -> (native page, full identifying window, discriminating ink)
    objects={}
    with pymupdf.open(REF/(spec['source']+'.pdf')) as doc:
        if op=='burst':
            text='The blue aperture marker' if state=='new' else 'The blue marker'
            objects['word']=(base,locate(doc,base,text),locate(doc,base,'aperture marker' if state=='new' else 'blue marker'))
        if op in ('cell','row'):
            words=doc[base-1].get_text('words')
            row=('11' if state=='new' and op=='row' else '10') if base==3 else ('F%03d-05'%(base-5)+('b' if state=='new' and op=='row' else ''))
            ident=next(w for w in words if w[4]==row and 150<w[0]<220)
            line=[w[:4] for w in words if abs(w[1]-ident[1])<1]
            assert len(line)==5,(row,line)
            objects['entry']=(base,union(line),max(line,key=lambda w:w[0]))
            heading=locate(doc,base,'Broad profiles near a close companion' if base==3 else 'Residuals and quality control')
            heading[1]+=3  # Ignore any preceding table rule at the edge of the font box.
            objects['following_table']=(base,heading,None)
        if op=='word':
            name='grey' if state=='new' else 'blue'
            objects['word']=(base,locate(doc,base,'The '+name+' marker'),locate(doc,base,name))
        if op=='math':
            n,b=spec['formula'];words=doc[n-1].get_text('words')
            parts=[w[:4] for w in words if abs(w[1]-b[1])<16 and 260<w[0]<330]
            bb=union(parts)
            frac=[w[:4] for w in words if 290<w[0]<302 and w[4] in ('x','y') and abs(w[1]-b[1])<16]
            objects['display_formula']=(n,bb,union(frac))
            objects['following_line']=(base,locate(doc,base,'is recorded before the offset is added.'),None)
        if op=='math-inline':
            n,b=spec['following_math']
            words=doc[n-1].get_text('words')
            frac=[w[:4] for w in words if w[4] in ('x','y') and 112<w[0]<130 and abs(w[1]-b[1])<17]
            end=locate(doc,n,'is recorded')
            objects['inline_formula']=(n,union([b,end]+frac),union(frac))
        if op in ('image','paste','delete','math-inline'):
            n,b=spec['downstream']
            objects['following_paragraph']=(n,locate(doc,n,'Downstream observations begin with an independent sky estimate.'),None)
        if op=='image' and state=='new':
            img=doc[base-1].get_image_info()[-1]['bbox']
            objects['inserted_image']=(base,img,None)
        if (op=='paste' and state=='new') or (op=='delete' and state=='old'):
            for n in range(base,min(base+1,len(doc))+1):
                for b in doc[n-1].get_text('blocks'):
                    match=re.match(r'Supplementary note (\d+)\.',b[4])
                    if match:
                        i=int(match[1])
                        idbox=locate(doc,n,f'Supplementary note {i}.')
                        digits=[w[:4] for w in doc[n-1].get_text('words') if w[4]==f'{i}.' and abs(w[1]-idbox[1])<2 and 125<w[0]<175]
                        objects[f'note{i:02}']=(n,b[:4],digits[0] if digits else idbox)
    bimg=blur(ref)
    def make(obj):
        n,b,ident=obj
        x,y,r,t=rect(b)
        # Exclude the inter-line leading from TeX's font bounding box.
        shade=ref[y:t,x+(n-base)*W:r+(n-base)*W]
        yy,xx=np.where(shade<213)
        if not len(xx):raise ValueError(('no ink',b))
        x0=max(x,x+int(xx.min())-1);x1=min(r,x+int(xx.max())+2)
        y0=max(y,y+int(yy.min())-1);y1=min(t,y+int(yy.max())+2)
        left=(n-base)*W
        small=None
        if ident is not None:
            i,j,k,l=rect(ident)
            small=(i-x0-1,j-y0,k-x0+1,l-y0)
        return dict(page=n,x=x0,y=y0,tpl=bimg[y0:y1,left+x0:left+x1],ident=small)
    return {name:make(obj) for name,obj in objects.items()}

def coeff(a,b):
    if a.shape!=b.shape or not a.size or min(a.shape)<1:return -1.
    return float(cv2.matchTemplate(a,b,cv2.TM_CCOEFF_NORMED)[0,0]) if a.std()>.5 and b.std()>.5 else -1.

def match(im,tpl):
    return cv2.matchTemplate(im,tpl,cv2.TM_CCOEFF_NORMED)

def candidates(score,threshold,limit,rx,ry):
    arr=score.copy()
    for _ in range(limit):
        _,s,_,(x,y)=cv2.minMaxLoc(arr)
        if s<threshold:return
        yield x,y,s
        arr[max(0,y-ry):y+ry+1,max(0,x-rx):x+rx+1]=-1

def ident_score(im,obj,x,y):
    tpl=obj['tpl'];sz=obj['ident']
    if sz is None:return 1.
    i,j,k,l=sz
    i,j=max(0,i),max(0,j);k,l=min(tpl.shape[1],k),min(tpl.shape[0],l)
    return coeff(im[y+j:y+l,x+i:x+k],tpl[j:l,i:k])

def find(im,obj,base,key,exclude_image=False):
    tpl=obj['tpl'];h,w=tpl.shape
    sc=match(im,tpl)
    results=[]
    # First-page fixtures already contain the identical picture above the edit.
    for x,y,s in candidates(sc,.65,8,12,8):
        if x//W!=(x+w-1)//W:continue
        if exclude_image and x<W and y<340:continue
        ident=ident_score(im,obj,x,y)
        if ident < (.65 if 'formula' in key or key=='word' else .72):continue
        if s<(.82 if 'formula' in key else .84):continue
        results.append(dict(page=base+x//W,x=x%W,y=y,score=round(s,4),ident=round(ident,4)))
    return results

def best_near(im,obj,x,y,rad=2):
    tpl=obj['tpl'];h,w=tpl.shape
    a=max(0,x-rad);b=max(0,y-rad);c=min(im.shape[1],x+w+rad);d=min(H,y+h+rad)
    if c-a<w or d-b<h:return (-1,x,y)
    _,s,_,(i,j)=cv2.minMaxLoc(match(im[b:d,a:c],tpl))
    return (s,i+a,j+b)

def notes(im,objects,base):
    # Locate the common prefix, then read the number against the 20 digit templates.
    # Use the whole paragraph as a second witness, including its continuation line.
    res={k:[] for k in objects}
    o=next(iter(objects.values()));prefix=o['tpl'][:11,:78]
    for x,y,_ in candidates(match(im,prefix),.76,32,25,7):
        options=[]
        for key,obj in objects.items():
            if abs(obj['x']-o['x'])>2:raise ValueError('unaligned paragraph templates')
            s,xx,yy=best_near(im,obj,x,y,2)
            if s<.73:continue
            di=ident_score(im,obj,xx,yy)
            options.append((.35*s+.65*di,s,di,key,xx,yy))
        if not options:continue
        _,s,di,key,xx,yy=max(options)
        if di<.66:continue
        res[key].append(dict(page=base+xx//W,x=xx%W,y=yy,score=round(s,4),ident=round(di,4)))
    return res

class Case:
    def __init__(self,c):
        self.c=c;self.base=c['page'];self.op=c['op']
        self.old=build(c,'old');self.new=build(c,'new')
    def observe(self,screen):
        im=blur(screen);old=self.old;new=self.new;out={}
        for k,obj in new.items():
            if k.startswith('note'):continue
            hits=find(im,obj,self.base,k,self.op=='image' and self.base==1 and k=='inserted_image')
            # Confirm that new glyphs, including a small inline fraction, win over the old glyphs.
            if k=='entry':
                hits=[h for h in hits if h['score']>=.92 and h['ident']>=.91]
            if k=='following_table':
                hits=[h for h in hits if h['page']==self.base]
            if k in ('word','inline_formula','display_formula'):
                confirmed=[]
                for hit in hits:
                    prior=old[k]
                    x=hit['x']+(hit['page']-self.base)*W;y=hit['y']
                    s0,x0,y0=best_near(im,prior,x+prior['x']-obj['x'],y+prior['y']-obj['y'],4)
                    old_id=ident_score(im,prior,x0,y0) if s0>.58 else 0
                    if .50*hit['score']+.50*hit['ident']>.50*s0+.50*old_id+.015:confirmed.append(hit)
                hits=confirmed
            out[k]=hits
        group={k:v for k,v in (old if self.op=='delete' else new).items() if k.startswith('note')}
        if group:out.update(notes(im,group,self.base))
        return out
