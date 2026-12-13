"""Screen-only measurements. Full two-slot equality is stricter than landmark agreement."""
from paper import *
import ink
from functools import lru_cache
import numpy as np,cv2,statistics as st,csv
design={(c['op'],c['position']):c for c in json.loads((HERE/'design.json').read_text())}
REVIEWED=json.loads((HERE/'reviewed.json').read_text())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def screen(c,state):
    return RUN/'reference-view'/f"{c[state]['source']}-p{c['page']}.png"
@lru_cache(None)
def matcher(key):return ink.Case(design[key])
@lru_cache(None)
def prefix_ref(i):
    with fitz.open(REF/'prefix.pdf') as d:
        b=d[i-1].search_for('The blue')[0];r=d[i-1].search_for('identifies')[0]
    x,y,u,v=ink.rect((b.x0,b.y0,r.x1,b.y1))
    return x,y,ink.blur(ink.pixels(RUN/'reference-screens'/f'prefix{i}.png'))[y:v,x:u]
def typed(im):
    a=ink.blur(im)
    opts=[]
    for i in range(1,10):
        x,y,tpl=prefix_ref(i)
        score,_,_=ink.best_near(a,{'tpl':tpl},x,y,12)
        opts.append((score,i))
    s,i=max(opts)
    return i if s>.83 else 0
@lru_cache(None)
def observe(key,h):
    obj=matcher(key); im=ink.pixels(RUN/'screens'/(h+'.png'))
    hits=obj.observe(im)
    result={}
    for k,places in hits.items():
        ref=obj.new.get(k,obj.old.get(k))
        result[k]=[[a['page']-ref['page'],a['x']-ref['x'],a['y']-ref['y']] for a in places]
    # Two manually read, hash-specific Table 1 screens. Confirm location with
    # row registration; never assign the expected coordinates by default.
    if REVIEWED.get(h)=='/'.join(key):
        a=ink.blur(im);t=obj.new['entry']
        score,x,y=ink.best_near(a,t,t['x'],t['y'],8)
        assert not result['entry'] and score>.92 and ink.ident_score(a,t,x,y)>.86
        result['entry']=[[0,x-t['x'],y-t['y']]]
    return result,typed(im) if key[0]=='burst' else 0
def check(key):
    obj=matcher(key)
    for state in ('old','new'):
        im=ink.pixels(screen(design[key],state));hits=obj.observe(im)
        if key[0]=='burst':print('typed',state,typed(im))
        invalid={}
        for k,places in hits.items():
            expect=k in (obj.new if state=='new' else obj.old) and (state=='new' or k.startswith(('note','following')))
            ref=(obj.new if state=='new' else obj.old).get(k)
            if expect:
                if len(places)!=1 or any(abs(places[0][v]-ref[v])>1 for v in ['page','x','y']):invalid[k]=places
            elif places:invalid[k]=places
        if invalid:print(key,state,'incorrect',str(invalid)[:300])
    if key[0] in ('paste','delete'):assert sum(k.startswith('note') for k in (obj.new|obj.old))==20
def verify_templates():
    for key in design:check(key)
    print('burst self', [typed(ink.pixels(RUN/'reference-screens'/f'prefix{i}.png')) for i in range(1,10)])
if __name__=='__main__':verify_templates()
