from native import *
import re
os.environ['ALESS_THERMAL_GUARD']='1'
# ALESS native benchmark only. Keep the original main/extra/long blocks intact.
def output_name(label,mode):
    if mode=='native' and not label.startswith('no-wait-'):
        return 'no-wait-'+label
    return label
out=RUN/output_name(sys.argv[1],sys.argv[2]);out.mkdir(exist_ok=True)
cases=json.loads((HERE/'design.json').read_text())
def ready():
    if (out/'resource-stop.txt').exists():raise RuntimeError('safety stop')
    while not (lid_open() and thermal_state()==0):time.sleep(10)
def run():
    native=sys.argv[2]=='native'
    if native:
        os.environ['TDOM_OWED_QUIET_MS']='0'
        if not out.name.startswith('no-wait-'):
            raise ValueError('refusing to mix 0 ms and legacy runs')
    ready()
    with (server(out) if native else contextlib.nullcontext()) as eng,sync_playwright() as pw:
        if not native:from controls import control
        br=pw.chromium.launch(channel='chrome');cdp=br.new_browser_cdp_session()
        chrome=next(p['id'] for p in cdp.send('SystemInfo.getProcessInfo')['processInfo'] if p['type']=='browser')
        for rep in range(1,int(sys.argv[3])+1):
            block=[]
            for c in cases:
                arms=['tdom'] if native else ['restart','full-build','paragraph']+(['paired-old','paired-local','paired-hold'] if c['op']=='math' else [])
                for arm in arms:
                    key=f"{rep}-{c['op']}-{c['position']}-{arm}"
                    if re.search(sys.argv[4],key) and not (out/(key+'.json')).exists():block.append((c,arm,key))
            random.Random(23010+rep).shuffle(block)
            for c,arm,key in block:
                ready()
                print(time.strftime('%T'),key,flush=True)
                ms={100:18000,500:70000}.get(c['length'],6000)
                try:
                    r=trial(*eng,br,chrome,c,'full',out,ms) if native else control(c,arm,br,chrome,out,ms)
                    assert lid_open() and r['max_saved']<=8
                    r.update(rep=rep,length=c['length'],system=arm)
                    (out/(key+'.json')).write_text(json.dumps(r))
                    print(round(r['frames'][-1][1]-r['zero']),r['max_saved'],[(e['event'],e.get('reason','')) for e in r.get('trace',[]) if e['event'] in ['fallback','wave','baseline-unavailable']],flush=True)
                except Exception as e:
                    (out/(key+'-error.txt')).write_text(repr(e));raise
        br.close()
if __name__=='__main__':run()
