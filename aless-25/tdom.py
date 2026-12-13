"""Record both visible pages, engine events, and sampled process-tree RSS."""
import argparse, contextlib, hashlib, json, os, random, signal, socket, subprocess, sys, threading, time
from pathlib import Path
import psutil
from playwright.sync_api import sync_playwright
from cases import HERE, INPUT, ROOT, RUN
sys.path.insert(0,str(ROOT))
from live_probe import fetch
from baseline import reference
from thermal import thermal_state,lid_open,wait_ready
W,H=595,842
ARM="""([mode,rev,n])=>{
 const pages=document.querySelector('#pages'),events=[];
 window.alessEvents=events;
 const initial=[...pages.querySelectorAll('.page')].filter(p=>[n,n+1].includes(+p.dataset.page));
 const covers=[];
 for(const p of initial){
   const img=p.querySelector('img.canon'); if(!img)throw Error('missing initial image');
   const c=new Image();c.src=img.currentSrc||img.src;
   c.style.cssText='position:fixed;pointer-events:none;z-index:99999;top:0;width:595px;height:842px;background:white;left:'+((+p.dataset.page-n)*595)+'px;';
   c.style.visibility=mode==='wait'?'visible':'hidden';document.body.append(c);
   covers.push([+p.dataset.page,c]);
 }
 function audit(){
   const states=[...pages.querySelectorAll('.page')].filter(p=>[n,n+1].includes(+p.dataset.page)).map(p=>({
   n:+p.dataset.page,canonical:+p.dataset.canonPresentedRev||0,final:p.classList.contains('is-final'),provisional:+p.dataset.provRev||0,
   src:p.dataset.canonPresentedSrc||null,chunks:[...p.querySelectorAll('.chunkwin')].map(e=>{
     const img=e.querySelector('img'),box=e.getBoundingClientRect(),hit=document.elementFromPoint(box.x+box.width/2,box.y+box.height/2);
     return {block:e.dataset.src,asset:img?.getAttribute('src'),ready:img?.complete,painted:!!hit && (hit===e || e.contains(hit)),cls:e.className,xy:[box.x,box.y,box.width,box.height]}
   })}));
   for(const [num,c] of covers)if(states.some(s=>s.n===num&&s.final&&s.canonical>rev))c.style.visibility='hidden';
   const desc=JSON.stringify(states);if(desc!==window.alessLast){events.push([performance.timeOrigin+performance.now(),states]);window.alessLast=desc}
 }
 let pending=false;const obs=new MutationObserver(()=>{if(!pending){pending=true;queueMicrotask(()=>{pending=false;audit()})}});
 obs.observe(pages,{subtree:true,attributes:true,attributeFilter:['class','data-canon-presented-rev','data-prov-rev'],childList:true});audit();
 pages.addEventListener('load',audit,true);
 return Promise.all(covers.map(x=>x[1].decode()))
}"""
def css(n):
    return f"""#pages {{position:fixed!important;inset:0!important;width:1190px!important;height:842px!important;padding:0!important;gap:0!important;display:flex!important;flex-direction:row!important;align-items:start!important;justify-content:start!important;overflow:hidden!important;background:#aaa!important}}
    #pages .page,#pages .outer-page {{display:none!important}} #pages .page[data-page="{n}"],#pages .page[data-page="{n+1}"] {{display:block!important;width:595px!important;height:842px!important;box-shadow:none!important;margin:0!important}}
    .pageno,.tdom-direct-editor {{visibility:hidden!important}}"""
@contextlib.contextmanager
def server(out):
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    env=dict(os.environ,PORT=str(port),TDOM_WORKDIR=str(out/'engine-work'),TDOM_MAX_CHECKPOINTS='8',TDOM_RENDER_CONCURRENCY='1',TDOM_SAMPLE='demo-lua.tex',TDOM_SHIP='0',ALESS_ACCEPT_LOG=str(out/'accepted.jsonl'),ALESS_COMPILE_LOG=str(out/'compile.jsonl'))
    with (out/'server.log').open('w') as log:
        proc=subprocess.Popen(['node','--import',str(HERE/'limits.mjs'),'--import',str(HERE/'accept.mjs'),'server.js'],cwd=ROOT/'engine',env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        stop=threading.Event()
        def guard():
            while not stop.wait(.4) and proc.poll() is None:
                try:
                    group=psutil.Process(proc.pid)
                    children=group.children(recursive=True)
                    mem=rss(proc.pid)
                    tex=sum(1 for child in children if child.is_running() and child.name() in ('lualatex','luahbtex','luatex'))
                    thermal=thermal_state() if os.getenv('ALESS_THERMAL_GUARD') else 0
                    if thermal>=2 or mem>=8*1024**3 or tex>=30 or psutil.virtual_memory().available<1.5*1024**3:
                        (out/'resource-stop.txt').write_text(f'RSS {mem}; TeX {tex}; thermal state {thermal}')
                        os.killpg(proc.pid,signal.SIGTERM)
                        return
                except psutil.NoSuchProcess:pass
        watcher=threading.Thread(target=guard,daemon=True);watcher.start()
        try:
            b=f'http://127.0.0.1:{port}'
            for _ in range(360):
                try:fetch(b,'/status');break
                except OSError:
                    if proc.poll() is not None:raise RuntimeError('server exited')
                    time.sleep(.25)
            yield b,proc.pid
        finally:
            stop.set();watcher.join();proc.terminate()
            try:proc.wait(timeout=6)
            except subprocess.TimeoutExpired:pass
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            proc.wait()
def idle(s,r):
    render=s['render']
    return s['canonical']['rev']==r and not s['canonical'].get('inFlight') and not s['busy'] and not s['queued'] and not render['queued'] and not render['active'] and not render['pumping']
def rss(pid):
    procs=[psutil.Process(pid)]
    procs+=procs[0].children(recursive=True)
    val=0
    for p in procs:
        try:val+=p.memory_info().rss
        except psutil.NoSuchProcess:pass
    return val
def trial(b,engine,br,chrome,c,mode,out,ms):
    f=INPUT/(c['old']['source']+'.tex');n=c['page']
    initial=fetch(b,'/open',dict(text=f.read_text(),filePath=str(f),projectRoot=str(INPUT)))
    rev=initial['layoutSrcRev']
    p=br.new_page(viewport={'width':W*2,'height':H},device_scale_factor=1)
    stop=threading.Event();thread=None
    try:
        p.goto(b+'/?embed=1&theme=light',wait_until='domcontentloaded')
        p.add_style_tag(content=css(n))
        count=min(2,c['old']['pages']-n+1)
        p.wait_for_function("""([n,r,k])=>{const ps=[...document.querySelectorAll('#pages .page')].filter(p=>[n,n+1].includes(+p.dataset.page));return ps.length===k && ps.every(p=>+p.dataset.canonPresentedRev===r && p.classList.contains('is-final') && p.querySelector('img.canon')?.complete)}""",arg=[n,rev,count],timeout=35000)
        end=time.monotonic()+60
        while not idle(fetch(b,'/status'),rev):
            if time.monotonic()>end:raise ValueError('background not settled')
            time.sleep(.25)
        initial_status=fetch(b,'/status')
        p.evaluate(ARM,[mode,rev,n])
        geom=p.locator('#pages .page:visible').evaluate_all('ps=>ps.map(p=>[+p.dataset.page,...["x","y","width","height"].map(k=>p.getBoundingClientRect()[k])])')
        assert all(row==[n+i,i*W,0,W,H] for i,row in enumerate(geom)),geom
        assets=out.parent/'screens';assets.mkdir(exist_ok=True)
        def snap():
            lo=time.time_ns()/1e6;raw=p.screenshot();hi=time.time_ns()/1e6
            h=hashlib.sha256(raw).hexdigest();file=assets/(h+'.png')
            if not file.exists():file.write_bytes(raw)
            return (lo,hi,h)
        old=snap();samples=[]
        def sampler():
            while not stop.is_set():
                samples.append([time.time_ns()/1e6,rss(engine),rss(chrome)])
                stop.wait(.1)
        thread=threading.Thread(target=sampler,daemon=True);thread.start()
        p.evaluate("""e=>{window.issue=performance.timeOrigin+performance.now();window.reply=null;fetch('/edit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(e)}).then(async r=>window.reply=[r.status,await r.json()])}""",dict(rev=rev,start=c['offset'],end=c['end'],text=c['insert']))
        frames=[]
        while True:
            frames.append(snap())
            if frames[-1][1]-frames[0][0]>=ms+150:break
        stop.set();thread.join()
        status=fetch(b,'/status')
        observation_events=p.evaluate('window.alessEvents')
        # A subsequent reopen would cancel a slow build. Observe it separately
        # after the display window, without adding post-deadline screen samples.
        settled=status
        until=time.monotonic()+35
        while settled['canonical']['rev']<rev+1 and time.monotonic()<until and not settled['canonical']['error']:
            time.sleep(.25);settled=fetch(b,'/status')
        reply=p.evaluate('window.reply')
        assert reply and reply[0]==200 and reply[1]['srcRev']==rev+1, str(reply)[:250]
        accepted=json.loads((out/'accepted.jsonl').read_text().splitlines()[-1])
        assert accepted['rev']==rev+1
        return dict(system='tdom-'+mode,op=c['op'],position=c['position'],zero=accepted['epoch'],issue=p.evaluate('window.issue'),old=old[2],frames=frames,rss=samples,
                    edit_route={k:reply[1].get(k) for k in ('backend','previewPolicy','previewReasons','residentEditCandidate','previewFallback','timing')},patch_types=[patch.get('type') for patch in reply[1].get('patches',[])],initial_status={k:initial_status.get(k) for k in ('canonical','checkpoints','checkpointBudget','render')},post_checkpoints=status.get('checkpoints'),post_walk=status.get('lastWalk'),response_fields=list(reply[1]),max_saved=status.get('alessMaxSaved'),initial_rev=rev,final_rev=status['srcRev'],canonical=status['canonical'],render=status['render'],last_edit=status['lastEdit'],events=observation_events,settled_rev=settled['canonical']['rev'],geometry=geom,browser=br.version,mode=initial['mode'],policy=initial['previewPolicy'])
    finally:
        stop.set()
        if thread:thread.join()
        p.close()
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('label');parser.add_argument('--pilot',action='store_true');parser.add_argument('--ms',type=int,default=5000);parser.add_argument('--reps',type=int,default=1);parser.add_argument('--only',default='');parser.add_argument('--start-rep',type=int,default=1);a=parser.parse_args()
    out=RUN/a.label;out.mkdir(parents=True,exist_ok=True)
    cases=json.loads((HERE/'reference-cases.json').read_text())
    if a.pilot:cases=[c for c in cases if (c['op'],c['position']) in [('math','middle'),('paste','end'),('word','start')]]
    with server(out) as (base,pid),sync_playwright() as pw:
        br=pw.chromium.launch(channel='chrome');cdp=br.new_browser_cdp_session()
        chrome=next(p['id'] for p in cdp.send('SystemInfo.getProcessInfo')['processInfo'] if p['type']=='browser')
        for r in range(a.start_rep,a.start_rep+a.reps):
            block=[(c,m) for c in cases for m in (['full','wait'] if c['op']=='math' and c['position']=='middle' else ['full'])]
            random.Random(12500+r).shuffle(block)
            for c,m in block:
                key=f"{r}-{c['op']}-{c['position']}-{m}"
                if a.only and a.only not in key:continue
                if (out/(key+'.json')).exists():continue
                if os.getenv('ALESS_THERMAL_GUARD'):
                    if (out/'resource-stop.txt').exists():raise RuntimeError('resource guard stopped the series')
                    wait_ready()
                try:data=trial(base,pid,br,chrome,c,m,out,a.ms)
                except Exception as err:
                    (out/(key+'-error.txt')).write_text(repr(err));raise
                if os.getenv('ALESS_THERMAL_GUARD') and not lid_open():raise RuntimeError('lid closed during trial')
                data['rep']=r;(out/(key+'.json')).write_text(json.dumps(data))
                print(key,'frames',len(data['frames']),'states',len(data['events']),flush=True)
        br.close()
