from paper import *
from paragraph_overlay import cache_positions as previous,active_paragraph,fragment
def cache_positions(pdf,n,op):
    if op=='burst':op='word'
    if op not in ['cell','row']:return previous(pdf,n,op)
    with fitz.open(pdf) as d:
        rows=d[n-1].get_text('blocks')
        i=next(i for i,b in enumerate(rows) if b[4].startswith(('Exposure\n','Radius (px)')))
        y,z=rows[i][1]-5,rows[i+1][3]+5
        return [n,y+5],[[n,y,z]]
def part(src,op,offset):
    if op=='delete':return 'Downstream observations begin with an independent sky estimate.'
    if op in ['cell','row','burst','previous']:
        marker='The blue ' if op in ['burst','previous'] else r'{\centering\begin{tabular}'
        return min((v for v in src.split('\n\n') if v.startswith(marker)),key=lambda v:abs(src.index(v)-offset))
    return active_paragraph(src,op,offset)
