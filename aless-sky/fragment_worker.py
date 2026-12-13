"""A warm single-use paragraph worker. Only the preamble is read before the edit."""
import pymupdf
import json, shutil, subprocess, sys
from pathlib import Path
from paper import P as INPUT
from local import fragment, part as active_paragraph
work,original,op=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]
shutil.copy(INPUT/'blurred.png',work)
preamble=original.read_text().split(r'\begin{document}',1)[0]
(work/'local.tex').write_text(preamble+r'''
\pagestyle{empty}
\begin{document}
\directlua{io.stdout:write("ALESS-READY",string.char(10));io.stdout:flush();io.read("*l")}
\input{fragment.tex}
\end{document}
''')
with subprocess.Popen(['lualatex','-no-shell-escape','-halt-on-error','-interaction=nonstopmode','local.tex'],cwd=work,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as worker:
    for line in worker.stdout:
        if 'ALESS-READY' in line:break
    else:raise RuntimeError('fragment warmup failed')
    print('READY',flush=True)
    e=json.loads(input())
    text=active_paragraph(e['changed'],op,e['offset'])
    if e.get('paired'):
        text=active_paragraph(e['changed'],'previous',e['offset'])+'\n\n'+text+'\n\n'+active_paragraph(e['changed'],'math-inline',e['offset'])
    result=fragment(worker,work,text)
    with pymupdf.open(work/'local.pdf') as doc:
        p=doc[0]
        if e.get('paired'):
            prev=p.search_for('The blue marker')[0];end=p.search_for('The reading')[0]
            mid=p.search_for('d =')[0]
            words=[w for w in p.get_text('words') if abs(w[1]-mid.y0)<16 and 250<w[0]<350]
            result.update(top=min(w[1] for w in words)-2,height=max(w[3] for w in words)-min(w[1] for w in words)+4,
                     followingTop=end.y0,previous=prev.y0,mathTop=mid.y0)
        elif op in ('cell','row','math','math-inline'):
            result.update(top=result['top']-5,height=result['height']+10,pad=5)
    print(json.dumps(result),flush=True)
