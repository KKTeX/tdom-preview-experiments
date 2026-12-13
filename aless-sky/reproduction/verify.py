"""Verify the frozen inputs and recompute all screen endpoints. No engine required."""
import csv, json, hashlib, statistics as st, sys, zipfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKY = HERE.parent
DATA = SKY / 'no-wait/results'
ARMS = ['tdom', 'paragraph', 'restart', 'full-build']
OPS = ['word','math','math-inline','image','paste','delete','cell','row','burst','length','placement']
def rows(name):
    with (DATA / (name+'.csv')).open() as f:
        return list(csv.DictReader(f))
def inputs():
    sources = {}
    cases = json.loads((SKY/'design.json').read_text())
    for case in cases:
        pair = []
        for state in ['old','new']:
            meta = case[state]
            p = SKY/'paper'/(meta['source']+'.tex')
            assert hashlib.sha256(p.read_bytes()).hexdigest()==meta['sha256'], p
            sources[p] = meta['pages']
            pair.append(p.read_text())
        assert pair[0][:case['offset']]+case['insert']+pair[0][case['end']:]==pair[1]
    assert len(cases)==29 and len(sources)==31
    return sources
def audit():
    inputs()
    trials=rows('trials')
    with zipfile.ZipFile(HERE/'observations.zip') as z:
        frames, refs, marks = (json.loads(z.read(n+'.json')) for n in ('frames','reference','landmarks'))
        for name in z.namelist():
            if name.startswith('screens/'):
                assert hashlib.sha256(z.read(name)).hexdigest()==Path(name).stem
        for c in json.loads((SKY/'design.json').read_text()):
            for idx,state in enumerate(['old','new']):
                img = z.read("reference-view/%s-p%s.png"%(c[state]['source'],c['page']))
                assert hashlib.sha256(img).hexdigest()==refs[c['op']+'/'+c['position']][idx]
        names=set(z.namelist())
    assert len(trials)==len(frames)==537 and set(frames)=={r['trial'] for r in trials}
    tolerance=defaultdict(list)
    patches=defaultdict(set)
    for r in trials:
        tid=r['trial']
        d=frames[tid]
        key=r['op']+'/'+r['pos']
        old,new=refs[key]
        assert (d['initial']==old)==(r['initial_ref']=='True')
        assert d['captures'][-1][2]==new and r['last_ref']=='True'
        assert all('screens/'+h+'.png' in names for h in [d['initial']]+[f[2] for f in d['captures']])
        f=d['captures']
        obs=[marks[key][i[2]] for i in f]
        def onset(bits, sustained=True):
            idx=(1+max((i for i,v in enumerate(bits) if not v),default=-1)
                 if sustained else bits.index(True))
            return f[idx][1], max(0,f[idx-1][0]) if idx else 0
        for k,bits in [('first',[v[0] for v in obs]),('stable',[v[1] for v in obs]),
                       ('exact',[v[2]==new for v in f])]:
            hi,lo=onset(bits,k!='first')
            assert abs(hi-float(r[k]))<.006 and abs(lo-float(r[k+'_lo']))<.006,(tid,k)
        prefixes=sorted({v[2] for i,v in zip(f,obs) if 0<v[2]<9 and i[1]<0})
        assert ' '.join(map(str,prefixes))==r['prefixes']
        for k,values in [('peak_engine_mib',[x[1] for x in d['rss']]),
                          ('peak_combined_mib',[x[1]+x[2] for x in d['rss']])]:
            assert round(max(values)/2**20,1)==float(r[k])
        if r['arm'].startswith('paired-'):
            patches[r['pos'],r['rep']].add(r['patch'])
        if r['op']=='math':
            for tol in [0,1,2]:
                ok=[all(len(x)==1 and x[0][0]==0 and max(map(abs,x[0][1:]))<=tol
                        for x in v[3].values()) for v in obs]
                tolerance[r['arm'],tol].append(onset(ok)[0])
        r['observed']=obs[next(i for i,v in enumerate(obs) if v[0])][3]
    for c in rows('math-tolerance'):
        s=tolerance[c['arm'],int(c['tolerance_px'])]
        assert len(s)==15 and abs(st.median(s)-float(c['stable_ms_median']))<.006
    assert len(patches)==15 and all(len(s)==1 and '' not in s for s in patches.values())
    return trials
def select(rows,op):
    if op=='placement':return [r for r in rows if r['arm'].startswith('paired-')]
    if op=='length':return [r for r in rows if r['op']=='word' and r['page']=='1' and int(r['rep'])<=3]
    return [r for r in rows if r['op']==op and r['arm'] in ARMS and r['length']=='25']
def summary(trials):
    out=csv.writer(sys.stdout)
    out.writerow(['experiment','op','arm','group','metric','n','q1','median','q3'])
    for i,op in enumerate(OPS,1):
        subset=select(trials,op)
        k='length' if op=='length' else 'page'
        groups=sorted({v[k] for v in subset},key=int)
        if op!='length' and len(groups)>1:groups.append('all')
        for arm in sorted({v['arm'] for v in subset}):
            for group in groups:
                rs=[v for v in subset if v['arm']==arm and (group=='all' or v[k]==group)]
                for metric in ['first','stable','exact','exact_lo','prefix_count','peak_engine_mib','peak_combined_mib','stable_minus_first']:
                    vals=[float(v[metric]) if metric!='stable_minus_first' else float(v['stable'])-float(v['first']) for v in rs]
                    q=st.quantiles(vals,n=4,method='inclusive')
                    out.writerow([i,op,arm,group,metric,len(vals),*[round(x,4) for x in q]])
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Run without -O')
    summary(audit())
