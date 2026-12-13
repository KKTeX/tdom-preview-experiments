from paper import *
import re
def manifest():
    cases=[]
    def add(n,page,op,pos,frm,to):
        base='sky'+str(n);orig=(P/(base+'.tex')).read_text()
        pieces=orig.split('\\newpage')
        assert pieces[page-1].count(frm)==1,(op,frm)
        pieces[page-1]=pieces[page-1].replace(frm,to)
        txt='\\newpage'.join(pieces)
        name=base+'-'+op+'-'+pos
        file=P/(name+'.tex');dest=REF/(name+'.pdf')
        if not file.exists() or file.read_text()!=txt or not dest.exists():
            file.write_text(txt)
            subprocess.run(['lualatex','-no-shell-escape','-interaction=batchmode','-halt-on-error','-output-directory='+str(REF),file.name],cwd=P,stdout=subprocess.DEVNULL,check=True)
        def meta(src):
            with fitz.open(REF/(src+'.pdf')) as pdf:
                def at(s):
                    for j in range(page-1,min(page+1,len(pdf))):
                        hit=pdf[j].search_for(s)
                        if hit:return [j+1,list(hit[0])]
                return dict(source=src,pages=len(pdf),sha256=hashlib.sha256((P/(src+'.tex')).read_bytes()).hexdigest(),downstream=at('Downstream observations'),formula=at('d ='),following_math=at('The reading'),previous=at('The blue marker') or at('The grey marker'))
        def make(op,a,b,x,y):
            i,j,t=splice(x,y)
            cases.append(dict(op=op,position=pos,page=page,length=n,old=a,new=b,offset=i,end=j,insert=t))
            print(name,op,b['pages'],a['downstream'] and a['downstream'][0],b['downstream'] and b['downstream'][0],flush=True)
            (HERE/'design.json').write_text(json.dumps(cases,indent=1))
        a,b=meta(base),meta(name)
        make(op,a,b,orig,txt)
        if op=='paste':make('delete',b,a,txt,orig)
    for page,pos in zip([1,13,25],['start','middle','end']):
        add(25,page,'word',pos,'blue marker','grey marker')
        add(25,page,'math',pos,'d = x','d = '+r'\frac{x}{y}')
        add(25,page,'math-inline',pos,r'\(x\)',r'\(\frac{x}{y}\)')
        for op,part in [('image',IMG),('paste',PASTE)]:
            add(25,page,op,pos,'Downstream observations',part+'\n\nDownstream observations')
    for page,pos in zip([3,13,25],['start','middle','end']):
        src=(P/'sky25.tex').read_text().split('\\newpage')[page-1]
        row=next(r for r in src.splitlines() if r.startswith('10 & ' if page==3 else f'F{page-5:03}-05 & '))
        add(25,page,'cell',pos,row,row.replace(row.split(' & ')[-1].split()[0],'0.8123'))
        extra=('11 & 1.0000 & 0.9973 & 0.9726 & 0.8933' if page==3 else f'F{page-5:03}-05b & 42.12 & 12997 & 149.7 & 0.8123')+r' \\'
        add(25,page,'row',pos,row,row+'\n'+extra)
    add(25,13,'burst','middle','blue marker','blue aperture marker')
    for n in [1,5,100,500]:add(n,1,'word',str(n)+'pp','blue marker','grey marker')
if __name__=='__main__':manifest()
