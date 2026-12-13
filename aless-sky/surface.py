from paper import *
from scoring import design,screen,digest
from baseline import urls
from tdom import css
from playwright.sync_api import sync_playwright
out=RUN/'reference-view';out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    br=pw.chromium.launch(channel='chrome')
    p=br.new_page(viewport=dict(width=1190,height=842),device_scale_factor=1)
    p.set_content('<!doctype html><meta charset="utf-8"><div id="pages"></div>')
    p.add_style_tag(content=(ROOT/'engine/web/style.css').read_text())
    for key,c in design.items():
        n=c['page']
        for s in ['old','new']:
            path=out/screen(c,s).name
            if path.exists():continue
            u=urls(REF/(c[s]['source']+'.pdf'),n)
            style=p.add_style_tag(content=css(n))
            p.evaluate("""async ([n,urls])=>{
            pages.replaceChildren();
            for(const url of urls){
                const d=document.createElement('div');d.dataset.page=n++;d.className='page is-final';
                d.style.width='595px';d.style.height='842px';
                const i=new Image();i.className='canon';i.decoding='async';i.src=url;await i.decode();
                d.appendChild(i);pages.appendChild(d);
            }}""",[n,u])
            p.screenshot(path=path);style.evaluate('s=>s.remove()')
    br.close()
