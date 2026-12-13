"""Full-document LuaLaTeX, with a fixed-zoom Poppler SVG viewer in Chrome."""
import argparse, base64, hashlib, json, random, shutil, subprocess, threading, time
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from cases import HERE, INPUT, REF, RUN
import pymupdf
W,H=595,842
HTML="""<style>*{margin:0}body{display:flex;background:#aaa}img{display:block;width:595px;height:842px}</style>
<script>async function show(urls){const images=await Promise.all(urls.map(async u=>{const i=new Image();i.src=u;await i.decode();return i}));document.body.replaceChildren(...images)}
async function edit(payload){const r=await fetch('/edit',{method:'POST',body:JSON.stringify(payload)});if(!r.ok)throw Error(await r.text());await show(await r.json());window.displayDone=true}</script><body></body>"""
def now():return time.monotonic_ns()/1e6

def urls(pdf,page):
    with pymupdf.open(pdf) as d:n=len(d)
    return ['data:image/svg+xml;base64,'+base64.b64encode(subprocess.check_output(
        ['pdftocairo','-svg','-f',str(p),'-l',str(p),'-noshrink','-nocenter',pdf,'-'])).decode()
        for p in (page,page+1) if p<=n]

@lru_cache(maxsize=64)
def reference(name,page):return urls(REF/(name+'.pdf'),page)

def run(out,items,deadline):
    out.mkdir(parents=True,exist_ok=False)
    state={}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send(self,data,mime='application/json',code=200):
            self.send_response(code);self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def do_GET(self):self.send(HTML.encode(),'text/html')
        def do_POST(self):
            try:
                event=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                src=state['src']; changed=src[:event['start']]+event['text']+src[event['end']:]
                assert changed==state['expected']
                state['accepted']=now()
                f=out/'work'/'paper.tex';f.write_text(changed)
                proc=subprocess.run(['lualatex','-halt-on-error','-interaction=batchmode','paper.tex'],cwd=f.parent,stdout=subprocess.DEVNULL)
                assert proc.returncode==0
                state['typeset']=now()
                data=urls(f.with_suffix('.pdf'),state['page'])
                self.send(json.dumps(data).encode())
            except Exception as e:self.send(repr(e).encode(),'text/plain',500)
    (out/'work').mkdir()
    shutil.copy(INPUT/'survey-marker.png',out/'work')
    serv=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=serv.serve_forever,daemon=True).start()
    cache={}
    with sync_playwright() as pw:
        br=pw.chromium.launch(channel='chrome')
        p=br.new_page(viewport={'width':W*2,'height':H},device_scale_factor=1)
        p.goto('http://127.0.0.1:'+str(serv.server_port))
        print(br.version,flush=True)
        def snap():
            lo=now();raw=p.screenshot();return lo,now(),hashlib.sha256(raw).hexdigest(),raw
        for rep,c in items:
            a,b=c['old']['source'],c['new']['source']
            n=c['page'];key=f"{rep}-{c['op']}-{c['position']}"
            def display(name):
                p.evaluate('u=>show(u)',reference(name,n));p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
                _,_,h,raw=snap()
                asset=out/(h+'.png')
                if not asset.exists():asset.write_bytes(raw)
                cache[(name,n)]=h
                return h
            if (b,n) not in cache:display(b)
            old=display(a); new=cache[(b,n)]
            assert old!=new
            for ext in ('.aux','.log','.pdf','.tex'):
                (out/'work'/('paper'+ext)).unlink(missing_ok=True)
            state.clear();state.update(src=(INPUT/(a+'.tex')).read_text(),expected=(INPUT/(b+'.tex')).read_text(),page=n)
            p.evaluate("""payload=>{window.displayDone=false;window.err=null;edit(payload).catch(e=>window.err=String(e))}""",dict(start=c['offset'],end=c['end'],text=c['insert']))
            frames=[]
            while True:
                lo,hi,h,raw=snap()
                frames.append([lo,hi,h])
                if h not in (old,new) and not (out/(h+'.png')).exists():(out/(h+'.png')).write_bytes(raw)
                if 'accepted' in state and hi-state['accepted']>=deadline:break
                if len(frames)>400:raise RuntimeError('no accepted edit')
            assert p.evaluate('window.err') is None
            z=state['accepted']
            row=dict(system='LuaLaTeX',rep=rep,op=c['op'],position=c['position'],clock='host monotonic ms',zero=z,typeset_ms=state['typeset']-z,old=old,new=new,
                     frames=[[round(lo-z,3),round(hi-z,3),h] for lo,hi,h in frames],observed_ms=frames[-1][1]-z,browser=br.version)
            (out/(key+'.json')).write_text(json.dumps(row))
            print(key,round(row['typeset_ms']),frames[-1][-1]==new,flush=True)
        br.close()
    serv.shutdown()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('label');p.add_argument('--reps',type=int,default=1);p.add_argument('--pilot',action='store_true');p.add_argument('--ms',type=int,default=2200);a=p.parse_args()
    cases=json.loads((HERE/'reference-cases.json').read_text())
    if a.pilot:cases=[c for c in cases if (c['op'],c['position']) in [('math','middle'),('paste','end'),('word','start')]]
    items=[]
    for r in range(1,a.reps+1):
        block=list(cases);random.Random(82500+r).shuffle(block);items.extend((r,c) for c in block)
    run(RUN/a.label,items,a.ms)
