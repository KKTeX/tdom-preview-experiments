from scoring import *
import collections,sys
RESULTS=HERE/'results'
def judge(key,h):
    places,prefix=observe(key,h)
    op=key[0]
    if op=='delete':visible=all(not v for k,v in places.items() if k.startswith('note'))
    elif op=='paste':visible=any(v for k,v in places.items() if k.startswith('note'))
    else:visible=bool(places[dict(word='word',math='display_formula',image='inserted_image',burst='word',row='entry',cell='entry').get(op,'inline_formula')])
    correct=all((len(rows)==1 and rows[0][0]==0 and max(map(abs,rows[0][1:]))<=1) if k in matcher(key).new else not rows for k,rows in places.items())
    if op=='burst':visible=prefix==9;correct=correct and visible
    return bool(visible),correct,prefix,places
@lru_cache(None)
def refhash(key):return tuple(digest(screen(design[key],state)) for state in ('old','new'))
@lru_cache(None)
def pdfhashes(path):
    with fitz.open(path) as d:
        return [hashlib.sha256(p.get_pixmap().samples).hexdigest() for p in d]
def measure(path,verify):
    d=json.loads(path.read_text());key=d['op'],d['position'];c=design[key]
    ref0,ref=refhash(key)
    old=d['old'];assert len(d['keys'])==(9 if key[0]=='burst' else 1)
    assert all(t[2]==200 for t in d['keys'])
    zero=d['zero']
    trace=d.get('trace',[])
    accepted=[e['epoch'] for e in d['accepted']] if 'accepted' in d else [e['at'] for e in trace if e['event']=='accepted']
    assert len(accepted)==len(d['keys'])
    end=accepted[-1];limit={100:18000,500:70000}.get(c['length'],6000)
    def records(kind):return [e for e in trace if e['event']==kind]
    frames=d['frames']
    obs=[judge(key,f[2]) for f in frames]
    def timed(bits,stable=False):
        i=(max((j for j,x in enumerate(bits) if not x),default=-1)+1 if stable else next((j for j,x in enumerate(bits) if x),len(bits)))
        if i>=len(bits) or frames[i][1]-zero>limit:return None,None
        return (round(frames[i][1]-end,2),round(max(0,frames[i-1][0]-end),2) if i else 0)
    first,firstlo=timed([v[0] for v in obs])
    stable,stablelo=timed([v[1] for v in obs],True)
    exact,exactlo=timed([f[2]==ref for f in frames],True)
    prefix=sorted(set(v[2] for f,v in zip(frames,obs) if 0<v[2]<9 and f[1]<end))
    interim=[v for v,f in zip(obs,frames) if f[2] not in (ref,ref0)]
    delta=[v[3]['display_formula'][0][2] for v in interim if key[0]=='math' and v[3]['display_formula']]
    restart=(records('restart-decision') or [{}])[-1]
    patch=(records('paragraph-ready') or [{}])[-1]
    check=None;hashcode=d.get('replay')
    if hashcode and verify:
        actual=pdfhashes(RUN/'replays'/(hashcode+'.pdf'))
        expected=pdfhashes(REF/(c['new']['source']+'.pdf'))
        check=actual==expected
        if not check:print('replay diff',path.name,len(actual),len(expected),[i+1 for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:5])
    if old!=ref0 or frames[-1][2]!=ref or not obs[-1][1] or judge(key,old)[0]:print('check',path.name,old==ref0,frames[-1][2]==ref,obs[-1][1],judge(key,old)[0])
    return dict(trial=path.stem,arm=d['system'],rep=d['rep'],op=key[0],pos=key[1],length=c['length'],page=c['page'],first=first,first_lo=firstlo,stable=stable,stable_lo=stablelo,exact=exact,exact_lo=exactlo,deadline=limit,initial_ref=old==ref0,last_ref=frames[-1][2]==ref,early_unsettled=any(v[0] and not v[1] for v in interim),early_dy_px=delta[0] if delta else None,peak_engine_mib=round(max(r[1] for r in d['rss'])/2**20,1),peak_combined_mib=round(max(r[1]+r[2] for r in d['rss'])/2**20,1),max_saved=d['max_saved'],frame_gap=round(st.median(b[1]-a[1] for a,b in zip(frames,frames[1:])),2),issue_lag=round(zero-d['issue'],2),prefix_count=len(prefix),prefixes=' '.join(map(str,prefix)),keys_ms=round(end-zero,2),decision=restart.get('mode'),boundary=restart.get('boundary'),distance=restart.get('pageDistance'),fallback=' '.join(str(v.get('reason')) for v in records('fallback')),patch=patch.get('assetSha256'),replay=hashcode,all_pages_match=check)
def write(name,rows):
    with (RESULTS/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':
    args=sys.argv[1:] or ['main','long']
    paths=sorted(p for group in args for p in (RUN/group).glob('*.json'))
    rows=[measure(p,True) for p in paths]
    write('-'.join(args)+'.csv',rows)
    traces={}
    for path in paths:
        d=json.loads(path.read_text());key=d['op'],d['position']
        for h in set([d['old']]+[f[2] for f in d['frames']]):
            traces.setdefault('/'.join(key),{})[h]=judge(key,h)
    (RESULTS/('-'.join(args)+'-landmarks.json')).write_text(json.dumps(traces))
    print(len(rows),collections.Counter(r['arm'] for r in rows))
