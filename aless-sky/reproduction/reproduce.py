"""Offline image check or fresh, guarded macOS measurements in a clean checkout."""
import hashlib, json, os, subprocess, sys, tempfile, zipfile
from pathlib import Path
from verify import HERE, SKY, inputs

ROOT=SKY.parent
RUN=ROOT/'runs/sky'
REV='a3ffef9593b7dbfd6c5fe7098d0c25dafc153a64'
sys.path.insert(0,str(SKY))
def compile_paper(folder):
    import pymupdf
    folder.mkdir(exist_ok=True,parents=True)
    for f,n in inputs().items():
        subprocess.run(['lualatex','-no-shell-escape','-interaction=batchmode','-halt-on-error',
                        '-output-directory='+str(folder),f.name],cwd=f.parent,check=True,stdout=subprocess.DEVNULL)
        with pymupdf.open(folder/(f.stem+'.pdf')) as d:assert len(d)==n
    print('31 manuscripts compiled with expected page counts')
def check_images():
    import paper
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        compile_paper(p/'reference')
        with zipfile.ZipFile(HERE/'observations.zip') as z:
            z.extractall(p)
        paper.RUN=p
        paper.REF=p/'reference'
        import measure
        marks=json.loads((p/'landmarks.json').read_text())
        for k, by_hash in marks.items():
            for h,record in by_hash.items():
                actual=measure.judge(tuple(k.split('/')),h)
                assert json.loads(json.dumps(actual))==record,(k,h)
        print('Verified all landmark records:',sum(map(len,marks.values())))
def live():
    if sys.platform!='darwin':raise SystemExit('The lid and thermal guards require a Mac laptop.')
    if RUN.exists():raise SystemExit('Use a fresh clone. Existing runs/sky will not be overwritten.')
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT/'engine',text=True).strip()!=REV:
        raise SystemExit('Initialize the pinned engine submodule first.')
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT/'engine'):
        raise SystemExit('Use an unmodified engine checkout.')
    if any(k.startswith('TDOM_') and k!='TDOM_MAX_CHECKPOINTS' for k in os.environ) or os.getenv('NODE_OPTIONS'):
        raise SystemExit('Use a clean shell without TDOM overrides or NODE_OPTIONS.')
    os.environ.update(TDOM_MAX_CHECKPOINTS='8',TDOM_RENDER_CONCURRENCY='1',TDOM_SHIP='0')
    compile_paper(RUN/'reference')
    for d in ['screens','work','replays']:(RUN/d).mkdir(exist_ok=True)
    def run(name,*args):
        subprocess.run([sys.executable,str(SKY/name),*args],cwd=ROOT,check=True)
    run('references.py')
    run('surface.py')
    series=[
        ('controls','controls','5',r'^([123]-(?!.*(100pp|500pp))|[45]-(word|math|image|paste|delete)-.*(middle|end|start)-)'),
        ('clong','controls','3','(100pp|500pp)'),
        ('no-wait-main','native','3','^(?!.*(100pp|500pp))'),
        ('no-wait-extra','native','5','^[45]-(word|math|image|paste|delete)-.*(middle|end|start)-tdom$'),
        ('no-wait-long','native','3','(100pp|500pp)')]
    for args in series:
        if list(RUN.glob('*/resource-stop.txt')):raise SystemExit('Resource stop')
        run('run.py',*args)
    import finalize,measure,review
    out=RUN/'rescore'
    out.mkdir()
    import pymupdf
    metadata=[]
    for src in inputs():
        path=RUN/'reference'/(src.stem+'.pdf')
        with pymupdf.open(path) as pdf:
            author=pdf.metadata['author']
        assert author=='Kosei Kawaguchi'
        metadata.append(dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                             metadata={'Author':author},issues=[]))
    (out/'metadata.json').write_text(json.dumps(metadata))
    finalize.RESULTS=measure.RESULTS=review.RESULTS=out
    review.arms['tdom']='TDOM (0 ms)'
    finalize.finalize(tuple(x[0] for x in series))
    print('Fresh measurements:',out)
if __name__=='__main__':
    if not __debug__:raise SystemExit('Do not disable assertions')
    if sys.argv[1:]==['images']:check_images()
    elif sys.argv[1:]==['live']:live()
    else:raise SystemExit('Usage: reproduce.py images | live')
