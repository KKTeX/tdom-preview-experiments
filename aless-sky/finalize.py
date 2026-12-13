"""Score every retained trial. Keep independent layout, patch and replay audits."""
from review import *
import platform
def summarize(group):
    r=dict(n=len(group))
    for name in ['first','stable','exact','peak_engine_mib','peak_combined_mib','frame_gap','keys_ms','prefix_count','early_dy_px']:
        vals=sorted(x[name] for x in group if x[name] is not None)
        for label,f in [('median',st.median),('min',min),('max',max)]:
            r[name+'_'+label]=round(f(vals),2) if vals else None
    r.update(stable_by_500=sum(x['stable'] is not None and x['stable']<=500 for x in group),
             exact_by_500=sum(x['exact'] is not None and x['exact']<=500 for x in group),
             initial_ok=sum(x['initial_ref'] for x in group),last_ok=sum(x['last_ref'] for x in group),
             early_unsettled=sum(x['early_unsettled'] for x in group),fallback=sum(bool(x['fallback']) for x in group),
             verified_replay=sum(x['all_pages_match']==True for x in group))
    return r
def aggregate(rows,keys):
    by=collections.defaultdict(list)
    for row in rows:by[tuple(row[k] for k in keys)].append(row)
    return [{**dict(zip(keys,group)),**summarize(rs)} for group,rs in sorted(by.items())]
def finalize(groups=('main','extra','long','controls','clong')):
    files=sorted(p for name in groups for p in (RUN/name).glob('*.json'))
    keys=set()
    for key,c in design.items():
        nr=5 if c['op'] in ['word','math','math-inline','paste','delete','image'] and c['length']==25 else 3
        for i in range(1,nr+1):
            for name in list(arms)[:(7 if key[0]=='math' else 4)]:keys.add(f"{i}-{key[0]}-{key[1]}-{name}")
    assert len(files)==len(keys) and {f.stem for f in files}==keys,(len(files),len(keys),sorted(keys-{p.stem for p in files})[:8])
    verify_templates()
    rows=[];traces={};audit=[];saved=set()
    for p in files:
        d=json.loads(p.read_text());key=d['op'],d['position']
        t=measure(p,True);rows.append(t)
        assert t['max_saved']<=8
        if t['arm']=='restart' and not t['fallback']:assert t['decision']=='resumed' and t['all_pages_match'],p
        for h in set([d['old']]+[f[2] for f in d['frames']]):
            traces.setdefault('/'.join(key),{})[h]=judge(key,h)
            if h not in saved:assert digest(RUN/'screens'/(h+'.png'))==h;saved.add(h)
        audit.append(dict(file=str(p.relative_to(ROOT)),sha256=digest(p)))
    for p in json.loads((RESULTS/'metadata.json').read_text()):
        assert not p['issues'] and p['metadata']['Author']=='Kosei Kawaguchi'
        assert digest(Path(p['path']))==p['sha256']
    for c in design.values():
        for x in ('old','new'):
            assert digest(P/(c[x]['source']+'.tex'))==c[x]['sha256']
    write('trials.csv',rows)
    (RESULTS/'landmarks.json').write_text(json.dumps(traces))
    write('manifest.csv',audit)
    core=[t for t in rows if t['arm'] in list(arms)[:4] and t['length']==25 and t['op'] not in ['burst','cell','row']]
    ab=[t for t in rows if t['arm'].startswith('paired-')]
    table=[t for t in rows if t['op'] in ['cell','row']]
    length=[t for t in rows if t['op']=='word' and t['page']==1 and t['rep']<=3]
    for name,group,keys2 in [('conditions',rows,['length','op','page','arm']),('primary',core,['arm']),('by-operation',core+table,['op','arm']),('by-position',core,['pos','arm']),('placement',ab,['pos','arm']),('typing',[t for t in rows if t['op']=='burst'],['arm']),('length',length,['length','arm'])]:
        write(name+'.csv',aggregate(group,keys2))
    masks=collections.defaultdict(set)
    for t in ab:masks[t['pos'],t['rep']].add(t['patch'])
    assert all(len(s)==1 and None not in s for s in masks.values()),masks
    pairs=[]
    for g in (core,table):
        by=collections.defaultdict(dict)
        for x in aggregate(g,['op','page','arm']):by[x['op'],x['page']][x['arm']]=x
        for (op,n),systems in by.items():
            for field in ['first','stable','exact']:
                for other in ['restart','paragraph','full-build']:
                    a,b=[systems[s][field+'_median'] for s in ['tdom',other]]
                    pairs.append(dict(op=op,page=n,metric=field,other=other,tdom_ms=a,other_ms=b,tdom_lead_ms=round(b-a,2) if None not in [a,b] else None))
    write('comparisons.csv',pairs)
    build(rows,files)
    print('trials',len(rows),'screens',len(saved),'initial+final',sum(t['initial_ref'] and t['last_ref'] for t in rows),'replay',sum(t['all_pages_match']==True for t in rows),'fallback',sum(bool(t['fallback']) for t in rows),'censored',collections.Counter(k for k in ('first','stable','exact') for t in rows if t[k]==None))
    print('versions',set(json.loads(p.read_text())['browser'] for p in files),platform.platform())
if __name__=='__main__':finalize()
