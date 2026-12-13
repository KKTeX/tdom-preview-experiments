"""Run local TDOM variants sequentially, with fixed resources and screen recording."""
import argparse, contextlib, hashlib, json, os, random, signal, subprocess, tempfile, threading, time
from pathlib import Path

import psutil
from playwright.sync_api import sync_playwright
from paper import HERE, ROOT, RUN, REF
OLD=ROOT/"aless-25"
from local import cache_positions
from tdom import W,H,css,rss
from thermal import thermal_state,wait_ready,lid_open
import sys

def children(pid):
    try:return psutil.Process(pid).children(recursive=True)
    except psutil.NoSuchProcess:return []

@contextlib.contextmanager
def backend(c,work,log,stoppath):
    (work/'config.json').write_text(json.dumps(c))
    env=dict(os.environ,TDOM_RENDER_CONCURRENCY='1',TDOM_MAX_CHECKPOINTS='8',ALESS_PYTHON=sys.executable)
    node=subprocess.Popen(['node','--import',str(OLD/'limits.mjs'),'--import',str(HERE/'replay.mjs'),str(HERE/'variant.mjs'),str(work)],env=env,stdout=log,stderr=log,start_new_session=True)
    stop=threading.Event()
    def guard():
        while not stop.wait(.25) and node.poll() is None:
            try:
                peers=children(node.pid)
                num=sum(1 for p in peers if p.name() in ('lualatex','luatex','luahbtex'))
                used=rss(node.pid)
                if (os.getenv('ALESS_THERMAL_GUARD') and thermal_state()>=2) or used>=8*1024**3 or num>=30 or psutil.virtual_memory().available<1.5*1024**3:
                    stoppath.write_text(f'RSS {used}, TeX count {num}')
                    for p in reversed(peers):
                        with contextlib.suppress(psutil.NoSuchProcess):p.kill()
                    node.terminate();return
            except psutil.NoSuchProcess:pass
    watcher=threading.Thread(target=guard,daemon=True);watcher.start()
    try:
        end=time.monotonic()+190
        while not (work/'port').exists():
            if node.poll() is not None or time.monotonic()>end:raise RuntimeError('backend setup failed, see server.log')
            time.sleep(.05)
        yield f"http://127.0.0.1:{(work/'port').read_text()}",node.pid
    finally:
        stop.set();watcher.join()
        peers=children(node.pid);node.terminate()
        try:node.wait(7)
        except subprocess.TimeoutExpired:node.kill();node.wait()
        for p in reversed(peers):
            with contextlib.suppress(psutil.NoSuchProcess):p.kill()
def control(case,arm,br,chrome,out,ms):
    c=dict(case,arm=arm)
    if arm=='paragraph' or arm.startswith('paired-'):
        c['anchor'],c['masks']=cache_positions(REF/(c['old']['source']+'.pdf'),c['page'],c['op'])
    with tempfile.TemporaryDirectory(dir=out) as tmp,(out/'server.log').open('a') as log,backend(c,Path(tmp),log,out/'resource-stop.txt') as (url,pid):
        p=br.new_page(viewport=dict(width=2*W,height=H),device_scale_factor=1)
        stop=threading.Event();samples=[];sampler=None
        try:
            n=c['page'];p.goto(url,wait_until='domcontentloaded');p.add_style_tag(content=css(n))
            p.evaluate('async n=>{await connected;startPage=n;await showPages("initial",await (await fetch("/initial")).json())}',n)
            def snap():
                lo=time.time_ns()/1e6;raw=p.screenshot();hi=time.time_ns()/1e6
                digest=hashlib.sha256(raw).hexdigest();target=RUN/'screens'/(digest+'.png')
                if not target.exists():target.write_bytes(raw)
                return [lo,hi,digest]
            initial=snap();frames=[]
            def sample():
                while not stop.is_set():
                    samples.append([time.time_ns()/1e6,rss(pid),rss(chrome)]);stop.wait(.1)
            sampler=threading.Thread(target=sample,daemon=True);sampler.start()
            p.evaluate("e=>{("+ (HERE/'edit.js').read_text()+")(e)}",dict(rev=1,start=c['offset'],end=c['end'],text=c['insert'],burst=c['op']=='burst'))
            done=None
            while not frames or frames[-1][1]-frames[0][0]<ms+150:
                frames.append(snap())
                if len(frames)%3==0 and p.evaluate("fullPresented"):
                    if done is None:done=frames[-1][1]
                    elif frames[-1][1]-done>180:break
            data=p.evaluate("async()=>({...(await (await fetch('/trace')).json()),keys:window.keys,view:views,issue:window.issue})")
            if not data['zero'] or any(e['event']=='error' for e in data['trace']) or any(v[1]=='error' for v in data['view']):raise RuntimeError(str(data))
            pdf=Path(tmp)/'replay.pdf'
            if pdf.exists():
                import shutil
                archive=RUN/'replays';archive.mkdir(exist_ok=True)
                data['replay']=hashlib.sha256(pdf.read_bytes()).hexdigest()
                shutil.copy(pdf,archive/(data['replay']+'.pdf'))
            return dict(**data,op=c['op'],position=c['position'],system=arm,frames=frames,rss=samples,old=initial[2],browser=br.version)
        finally:
            stop.set()
            if sampler:sampler.join()
            p.close()
