# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0","numpy==2.3.5","pillow==12.0.0"]
# ///
"""Independent post-edit positive controls using the native canonical viewer and PDF bytes."""
import csv
import time
import sys
from pathlib import Path
import numpy as np
from playwright.sync_api import sync_playwright
from prepare import DOCS,EDITS,ROOT
from live_probe import fetch,server
from screen_trials import ref_pages,CSS,COUNT,W,H,pixels,region_score,groups,score


def main():
    refs,out=map(Path,sys.argv[1:])
    out=out.resolve();out.mkdir(parents=True,exist_ok=False)
    with server(out) as base,sync_playwright() as pw,(out/"controls.csv").open("w",newline="") as f:
        browser=pw.chromium.launch(channel="chrome")
        initial={d:ref_pages(browser,refs/(d+"-original")/(d+".pdf")) for d in sorted(DOCS)}
        w=csv.writer(f,lineterminator="\n");w.writerow(["document","edit","pass","local_error","global_error",
                                                       "old_error","old_tile_error","right_error","down_error"])
        for d in sorted(DOCS):
            for edit in EDITS:
                folder=(refs/(d+"-"+edit)).resolve()
                pdf=folder/(d+".pdf")
                correct=ref_pages(browser,pdf)
                boxes=groups(initial[d],correct)
                for rep in ("calibration","validation"):
                    positive_pdf=pdf if rep=="calibration" else ROOT/"runs/single-pass-dec07"/(d+"-"+edit)/(d+".pdf")
                    # Serve an immutable independently built SVG through the real viewer's same image element.
                    # Paired trial values then contain actual document output differences as well as presentation.
                    page=browser.new_page(viewport={"width":800,"height":H*COUNT+10},device_scale_factor=1)
                    try:
                        target=folder/(d+".tex")
                        report=fetch(base,"/open",{"filePath":str(target),"projectRoot":str(folder),"text":target.read_text()})
                        rev=report["layoutSrcRev"]
                        page.goto(base+"/?embed=1&theme=light",wait_until="domcontentloaded")
                        page.add_style_tag(content=CSS)
                        page.wait_for_function("""([r,n])=>{const p=[...document.querySelectorAll('#pages .page:not(.phantom)')];
                        return p.length===n&&p.every(e=>+e.dataset.canonPresentedRev===r&&e.classList.contains('is-final')&&e.querySelector('img.canon')?.complete)}""",arg=[rev,len(correct)],timeout=45000)
                        # Only the PDF bytes for the edited reference are ground truth. Replace img.src on a clone
                        # of the live shell so a bad engine-generated PDF cannot inflate the calibration tolerance.
                        import subprocess,base64
                        urls=[]
                        for n in range(1,len(correct)+1):
                            svg=subprocess.check_output(["pdftocairo","-svg","-f",str(n),"-l",str(n),"-noshrink","-nocenter",positive_pdf,"-"])
                            urls.append("data:image/svg+xml;base64,"+base64.b64encode(svg).decode())
                        page.evaluate("""async urls=>{for(const e of [...document.querySelectorAll('#pages .page:not(.phantom)')]){
                          const img=e.querySelector('img.canon').cloneNode(false);img.src=urls[+e.dataset.page-1];
                          await img.decode();e.replaceChildren(img);}}""",urls)
                        observed=pixels(page.screenshot(clip={"x":0,"y":0,"width":W,"height":H*len(correct)})).reshape(len(correct),H,W,3)
                        oldtiles=score(initial[d],correct,True) if len(initial[d])==len(correct) else ""
                        w.writerow([d,edit,rep,region_score(observed,correct,boxes),score(observed,correct,True),
                                    region_score(initial[d],correct,boxes),oldtiles,
                                    region_score(np.roll(correct,2,axis=2),correct,boxes),region_score(np.roll(correct,2,axis=1),correct,boxes)])
                        f.flush()
                    finally:
                        page.close()
        browser.close()

if __name__=="__main__":
    main()
