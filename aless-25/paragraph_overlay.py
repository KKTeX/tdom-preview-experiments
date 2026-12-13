"""Local paragraph-first control for the 25-page fixtures. No hosted service is used."""
import argparse
import json
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pymupdf
from playwright.sync_api import sync_playwright

from baseline import HTML, W, H, reference, urls
from cases import HERE, INPUT, REF, RUN

def cache_positions(pdf, page, case):
    """Index the old, already displayed paper before delivering the edit."""
    with pymupdf.open(pdf) as doc:
        blocks = [b for b in doc[page-1].get_text('blocks') if b[6] == 0]
        def locate(prefix):
            return next(b for b in blocks if b[4].startswith(prefix))
        if case == 'word':
            b = locate('The blue marker')
        elif case == 'math':
            b = locate('d =')
        elif case == 'math-inline':
            b = locate('The reading')
        elif case in ('paste', 'image'):
            b = locate('Downstream observations')
            return [page, b[1]], []
        else:
            mask = []
            for n in (page, page+1):
                for row in doc[n-1].get_text('blocks'):
                    if row[6] == 0 and row[4].startswith('Supplementary note '):
                        mask.append([n, row[1], row[3]])
                    if row[6] == 0 and row[4].startswith('Downstream observations'):
                        anchor = [n, row[1]]
            if len(mask) != 20:
                raise ValueError(f'Expected 20 cached paragraphs; found {len(mask)}')
            return anchor, mask
        return [page, b[1]], [[page, b[1], b[3]]]

def active_paragraph(source, case, offset):
    if case == 'delete':
        return 'Downstream observations begin at the next survey point.'
    markers = {'word':'The grey marker', 'math':r'\[ d =', 'math-inline':'The reading',
               'image':r'\noindent\includegraphics', 'paste':'Supplementary note 1.'}
    # Shared prefix bytes can extend into the insertion. Select the paragraph nearest the edit.
    chunks = source.split('\n\n')
    starts = []
    cursor = 0
    for chunk in chunks:
        if chunk.startswith(markers[case]):
            starts.append((max(cursor-offset, offset-(cursor+len(chunk)), 0),chunk))
        cursor += len(chunk)+2
    return min(starts,key=lambda v:v[0])[1]

def compile_pdf(work, source):
    (work/'paper.tex').write_text(source)
    subprocess.run(['lualatex','-no-shell-escape','-interaction=batchmode','-halt-on-error','paper.tex'],
                   cwd=work,stdout=subprocess.DEVNULL,check=True)
    return work/'paper.pdf'

def fragment(worker, work, text):
    (work/'fragment.tex').write_text(text+'\n')
    worker.communicate(input='start\n',timeout=20)
    if worker.returncode: raise RuntimeError('Local typesetting failed')
    pdf=work/'local.pdf'
    with pymupdf.open(pdf) as d:
        text_boxes=[b[:4] for b in d[0].get_text('blocks') if b[6]==0]
        images=[im['bbox'] for im in d[0].get_image_info()]
        boxes=text_boxes+images
        top=min(box[1] for box in boxes); bottom=max(box[3] for box in boxes)
    return dict(img=urls(pdf,1)[0],top=top,height=bottom-top)

def run(case, out):
    out.mkdir(parents=True,exist_ok=False)
    old,new=(case[k]['source'] for k in ('old','new'))
    src=(INPUT/(old+'.tex')).read_text()
    baseline=REF/(old+'.pdf'); n=case['page']; op=case['op']
    anchor,masks=cache_positions(baseline,n,op)
    expected=(INPUT/(new+'.tex')).read_text()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        root=Path(tmp)
        local=root/'local';full=root/'full'
        for path in (local,full):
            path.mkdir();shutil.copy(INPUT/'survey-marker.png',path)
        pre=src.split(r'\begin{document}',1)[0]
        (local/'local.tex').write_text(pre+r'''
\pagestyle{empty}
\begin{document}
\directlua{io.stdout:write("ALESS-READY",string.char(10));io.stdout:flush();io.read("*l")}
\input{fragment.tex}
\end{document}
''')
        browser=pw.chromium.launch(channel='chrome')
        p=browser.new_page(viewport={'width':W*2,'height':H},device_scale_factor=1)
        p.set_content(HTML)
        p.evaluate('u=>show(u)',reference(old,n))
        old_frame=p.screenshot(path=out/'initial.png')
        worker=subprocess.Popen(['lualatex','-no-shell-escape','-halt-on-error','-interaction=nonstopmode','local.tex'],
                                cwd=local,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in worker.stdout:
                if 'ALESS-READY' in line:break
            else:raise RuntimeError('LuaLaTeX worker did not reach the pre-edit checkpoint')
            changed=src[:case['offset']]+case['insert']+src[case['end']:]
            z=time.monotonic_ns()
            if changed!=expected:raise ValueError('Applied edit differs from fixture')
            elapsed=lambda: round((time.monotonic_ns()-z)/1e6,3)
            def full_job():
                pdf=compile_pdf(full,changed)
                compiled=elapsed()
                return dict(images=urls(pdf,n),compiled_ms=compiled)
            events=[]
            with ThreadPoolExecutor(max_workers=2) as pool:
                par=pool.submit(fragment,worker,local,active_paragraph(changed,op,case['offset']))
                all_pages=pool.submit(full_job)
                final=False
                for job in as_completed([par,all_pages]):
                    result=job.result()
                    if job is all_pages:
                        p.evaluate('u=>show(u)',result['images'])
                        frame=p.screenshot(path=out/'final.png');final=True
                        events.append(dict(event='full_document',compiled_ms=result['compiled_ms'],screenshot_end_ms=elapsed()))
                    elif not final:
                        p.evaluate("""async ({patch, anchor, masks, n})=>{
                           const img=new Image();img.src=patch.img;await img.decode();
                           const sx=595/595.276,sy=842/841.89;
                           function box(page,top,h){
                             const d=document.createElement('div');
                             Object.assign(d.style,{position:'fixed',left:(page-n)*595+'px',top:top*sy+'px',
                               width:'595px',height:h*sy+'px',overflow:'hidden',background:'white'});
                             document.body.appendChild(d);return d;
                           }
                           for(const [page,top,bottom] of masks)box(page,top,bottom-top);
                           const d=box(anchor[0],anchor[1],patch.height);
                           Object.assign(img.style,{position:'absolute',top:-patch.top*sy+'px'});d.appendChild(img)
                        }""",dict(patch=result,anchor=anchor,masks=masks,n=n))
                        partial=p.screenshot(path=out/'provisional.png')
                        events.append(dict(event='paragraph_overlay',screenshot_end_ms=elapsed(),changed_pixels=partial!=old_frame))
                    else:
                        events.append(dict(event='late_patch_discarded'))
            # Only now read the independently compiled edited reference. It never supplies a provisional patch.
            p.evaluate('u=>show(u)',reference(new,n))
            if p.screenshot()!=frame:raise RuntimeError('Final visible pages differ from the edited reference')
            (out/'trace.json').write_text(json.dumps(dict(operation=op,position=case['position'],anchor=anchor,
                       masked_old_regions=masks,events=events,final_equals_reference=True),indent=2)+'\n')
        finally:
            if worker.poll() is None:worker.kill();worker.wait()
            browser.close()
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('operation');parser.add_argument('position');parser.add_argument('output',type=Path)
    a=parser.parse_args()
    cases=json.loads((HERE/'reference-cases.json').read_text())
    run(next(c for c in cases if (c['op'],c['position'])==(a.operation,a.position)),a.output)
