from paper import HERE,P,RUN,ROOT
import tdom as t
t.INPUT=P
from tdom import *
from paper import HERE,P as INPUT,RUN,ROOT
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
        p.wait_for_function("""([n,r,k])=>{const ps=[...document.querySelectorAll('#pages .page')].filter(p=>[n,n+1].includes(+p.dataset.page));return ps.length===k && ps.every(p=>+p.dataset.canonPresentedRev===r && p.classList.contains('is-final') && p.querySelector('img.canon')?.complete)}""",arg=[n,rev,count],timeout=150000)
        end=time.monotonic()+150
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
        count=len(c['insert']) if c['op']=='burst' else 1
        p.evaluate("e=>{("+ (HERE/'edit.js').read_text()+")(e)}",dict(rev=rev,start=c['offset'],end=c['end'],text=c['insert'],burst=count>1))
        done=None
        frames=[]
        while True:
            frames.append(snap())
            if len(frames)%3==0 and p.evaluate("([rev,num])=>{const s=alessEvents.at(-1)[1];return s.length===num&&s.every(x=>x.final&&x.canonical===rev)}",[rev+count,min(2,c['new']['pages']-n+1)]):
                if done is None:done=frames[-1][1]
                elif frames[-1][1]-done>180:break
            if frames[-1][1]-frames[0][0]>=ms+150:break
        stop.set();thread.join()
        status=fetch(b,'/status')
        observation_events=p.evaluate('window.alessEvents')
        # A subsequent reopen would cancel a slow build. Observe it separately
        # after the display window, without adding post-deadline screen samples.
        settled=status
        until=time.monotonic()+35
        while settled['canonical']['rev']<rev+count and time.monotonic()<until and not settled['canonical']['error']:
            time.sleep(.25);settled=fetch(b,'/status')
        reply=p.evaluate('window.reply')
        assert reply and reply[0]==200 and reply[1]['srcRev']==rev+count, str(reply)[:250]
        accepted=json.loads((out/'accepted.jsonl').read_text().splitlines()[-1])
        assert accepted['rev']==rev+count
        return dict(system='tdom-'+mode,op=c['op'],position=c['position'],keys=p.evaluate('window.keys'),accepted=[json.loads(x) for x in (out/'accepted.jsonl').read_text().splitlines()[-count:]],zero=json.loads((out/'accepted.jsonl').read_text().splitlines()[-count])['epoch'],issue=p.evaluate('window.issue'),old=old[2],frames=frames,rss=samples,
                    edit_route={k:reply[1].get(k) for k in ('backend','previewPolicy','previewReasons','residentEditCandidate','previewFallback','timing')},patch_types=[patch.get('type') for patch in reply[1].get('patches',[])],initial_status={k:initial_status.get(k) for k in ('canonical','checkpoints','checkpointBudget','render')},post_checkpoints=status.get('checkpoints'),post_walk=status.get('lastWalk'),response_fields=list(reply[1]),max_saved=status.get('alessMaxSaved'),initial_rev=rev,final_rev=status['srcRev'],canonical=status['canonical'],render=status['render'],last_edit=status['lastEdit'],events=observation_events,settled_rev=settled['canonical']['rev'],geometry=geom,browser=br.version,mode=initial['mode'],policy=initial['previewPolicy'])
    finally:
        stop.set()
        if thread:thread.join()
        p.close()
