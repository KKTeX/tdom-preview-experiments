from paper import *
from baseline import HTML,W,H,urls
from playwright.sync_api import sync_playwright
out=RUN/'reference-screens';out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    br=pw.chromium.launch(channel='chrome')
    p=br.new_page(viewport=dict(width=W*2,height=H),device_scale_factor=1)
    p.set_content(HTML);p.add_style_tag(content='img{background:white}')
    for c in json.loads((HERE/'design.json').read_text()):
        for s in ('old','new'):
            name=c[s]['source'];n=c['page'];path=out/f'{name}-p{n}.png'
            if path.exists():continue
            p.evaluate('u=>show(u)',urls(REF/(name+'.pdf'),n));p.screenshot(path=path)
    # One independent page per valid typing prefix, including the trailing space.
    source=(P/'sky25.tex').read_text().split('\\newpage')[12]
    body=PRE+'\\newpage\n'.join(source.replace('blue marker','blue '+'aperture '[:i]+'marker') for i in range(1,10))+'\\end{document}'
    (REF/'prefix.tex').write_text(body)
    subprocess.run(['lualatex','-no-shell-escape','-interaction=batchmode','-halt-on-error','prefix.tex'],cwd=REF,stdout=subprocess.DEVNULL,check=True)
    for i in range(1,10):
        p.evaluate('u=>show(u)',urls(REF/'prefix.pdf',i))
        p.screenshot(path=out/f'prefix{i}.png')
    br.close()
