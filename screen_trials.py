# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0", "numpy==2.3.5", "pillow==12.0.0"]
# ///
"""Sample the live embed at fixed paper coordinates and score against independent PDFs."""
import argparse
import base64
import csv
import io
import json
import random
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from live_probe import fetch, server
from prepare import DOCS, EDITS, ROOT

W,H,COUNT=420,594,7
DURATION=12
CSS=f"""
#pages {{ position:fixed!important; inset:0!important; width:{W}px!important; height:{H*COUNT}px!important;
 padding:0!important; margin:0!important; gap:0!important; align-items:start!important; overflow:hidden!important;background:#aaa!important; }}
.page {{width:{W}px!important;height:{H}px!important; margin:0!important; box-shadow:none!important;}}
.pageno,.tdom-direct-editor {{visibility:hidden!important;}}
"""
STATE="""()=>Array.from(document.querySelectorAll('#pages .page:not(.phantom)')).map(e=>({
n:+e.dataset.page,c:e.classList.contains('is-final'),p:+e.dataset.provRev||0,
r:+e.dataset.canonPresentedRev||0,x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y}))"""


def pixels(data):
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


def ref_pages(browser,pdf):
    ref=browser.new_page(viewport={"width":W,"height":H},device_scale_factor=1)
    doc=pdf.stem
    count=int(next(x.split(":")[1] for x in subprocess.check_output(["pdfinfo",pdf],text=True).splitlines() if x.startswith("Pages:")))
    imgs=[]
    for n in range(1,count+1):
        svg=subprocess.check_output(["pdftocairo","-svg","-f",str(n),"-l",str(n),"-noshrink","-nocenter",pdf,"-"])
        url="data:image/svg+xml;base64,"+base64.b64encode(svg).decode()
        ref.set_content(f'<body style="margin:0;background:white"><img style="display:block;width:{W}px;height:{H}px" src="{url}"></body>')
        ref.evaluate("document.images[0].decode()")
        imgs.append(pixels(ref.screenshot()))
    ref.close()
    return np.stack(imgs)


def score(image,ref,tiles=False):
    diff=np.abs(image.astype(np.int16)-ref).max(axis=-1)
    if not tiles:
        return float(diff.mean()/255)
    y,x=np.arange(0,H,32),np.arange(0,W,32)
    sums=np.add.reduceat(np.add.reduceat(diff,y,axis=1),x,axis=2)
    area=np.outer(np.minimum(32,H-y),np.minimum(32,W-x))
    return float((sums/(255*area)).max())


def groups(old,new):
    common=min(len(old),len(new))
    boxes=[]
    for i in range(common):
        ys,xs=np.nonzero(np.any(old[i]!=new[i],axis=-1))
        if len(xs):
            boxes.append((i,int(ys.min()),int(ys.max()+1),int(xs.min()),int(xs.max()+1)))
    return boxes


def region_score(image,ref,boxes):
    return max(score(image[i,a:b,c:d],ref[i,a:b,c:d]) for i,a,b,c,d in boxes)


def feature_pixels(original,ref):
    n=min(len(original),len(ref))
    # Luminance contrast of at least 16/255 selects clearly gained/lost ink.
    delta=original[:n].astype(np.int16).mean(axis=-1)-ref[:n].astype(np.int16).mean(axis=-1)
    samples=[]
    for mask in (delta>=16,delta<=-16):
        idx=np.nonzero(mask)
        samples.append((idx,original[:n][idx].astype(np.int16),ref[:n][idx].astype(np.int16)))
    return samples


def feature_score(img,samples):
    out=[]
    stale=blank=total=0
    for idx,old,new in samples:
        if not len(old):
            out.append(None)
            continue
        observed=img[idx].astype(np.int16)
        eold=np.max(np.abs(observed-old),axis=1)
        enew=np.max(np.abs(observed-new),axis=1)
        out.append(round(float(np.mean(enew<eold)),5))
        stale+=int(np.sum(eold==0))
        blank+=int(np.sum((observed.min(axis=1)>=250)&(old.min(axis=1)<235)&(new.min(axis=1)<235)))
        total+=len(old)
    return out,stale/max(1,total),blank/max(1,total)


MODES=("full","no-provisional","no-patch","no-canonical","canonical-only")


def viewer_script():
    s=(ROOT/"engine/web/app.js").read_text()
    def change(at, new):
        nonlocal s
        if s.count(at)!=1:
            raise ValueError(at)
        s=s.replace(at,new)
    # Initialize before startup code (arm() is called only after the old paper has settled).
    s=(ROOT/"viewer_gate.js").read_text()+"\n"+s
    at="function chunkImageSrc(cmd) {"
    change(at,at+"""
      if(study.mode==='no-patch' && study.original.get(cmd.chunk)!==cmd.cv) {
        study.frozen++;
        return study.cached.get(cmd.chunk)||transparentArt;
      }""")
    at="function usesCanonicalSurface() {"
    change(at,at+"if(study.mode==='canonical-only') return true;")
    at="if (!committing.length) return traceStage('hold', null, { why: 'view-anchor' });"
    change(at,at+"""
      if(study.mode==='no-provisional') {
        const updated=committing.some(stage=>stage.dl.commands.some(cmd=>cmd.op==='chunk' &&
            !cmd.held && !cmd.st && study.original.get(cmd.chunk)!==cmd.cv));
        if(!updated) {study.held++; return;}
        study.admitted++;
      }""")
    return s


def trial(base,browser,doc,edit,mode,out,refs,reference_root,warm=False,burst=False):
    root=ROOT/"fixtures"
    f=root/(doc+".tex")
    original=refs[doc]
    key=(doc,edit)
    if key not in refs:
        refs[key]=ref_pages(browser,reference_root/(doc+"-"+edit)/(doc+".pdf"))
    exact=refs[key]
    boxes=groups(original,exact)
    assert boxes
    features=feature_pixels(original,exact)
    opened=fetch(base,"/open",{"text":f.read_text(),"filePath":str(f),"projectRoot":str(root)})
    rev=opened["layoutSrcRev"]
    page=browser.new_page(viewport={"width":800,"height":H*COUNT+10},device_scale_factor=1)
    script=viewer_script()
    page.route("**/app.js*",lambda route: route.fulfill(content_type="text/javascript",body=script))
    page.goto(base+"/?embed=1&theme=light",wait_until="domcontentloaded")
    page.add_style_tag(content=CSS)
    clip={"x":0,"y":0,"width":W,"height":H*COUNT}
    def snap():
        return pixels(page.screenshot(clip=clip)).reshape(COUNT,H,W,3)
    try:
        def settled(revision,count):
            page.wait_for_function("""([r,n])=>{const pages=[...document.querySelectorAll('#pages .page:not(.phantom)')];
            return pages.length===n && pages.every(e=>+e.dataset.canonPresentedRev===r && e.classList.contains('is-final')
            && e.querySelector('img.canon')?.complete)}""",arg=[revision,count],timeout=45000)
        settled(rev,len(original))
        name,old,new=EDITS[edit]
        source=(root/name).read_text()
        assert source.count(old)==1
        if warm:
            for text,npages in [(source.replace(old,new),len(exact)),(source,len(original))]:
                rehearse=fetch(base,"/edit",{"rev":rev,"start":0,"end":0,"text":"",
                    "overlays":[{"filePath":str(root/name),"text":text}]})
                rev=rehearse["srcRev"]
                settled(rev,npages)
        page.evaluate("mode=>window.studyArm(mode)",mode)
        before=snap()
        pos=page.evaluate(STATE)
        assert all(row["x"]==0 and row["y"]==(row["n"]-1)*H for row in pos),pos
        local_tol=region_score(before,original,boxes)
        global_tol=score(before[:len(original)],original,True)
        old_error=region_score(before,exact,boxes)
        # Controls determine whether this screen pipeline discriminates this edit.
        threshold_ok=old_error>local_tol and all(region_score(np.roll(exact,2,axis=ax),exact,boxes)>local_tol for ax in (1,2))
        payload={"studyMode":mode,"rev":rev,"start":0,"end":0,"text":"","overlays":[{"filePath":str(root/name),"text":source.replace(old,new)}]}
        peers=[]
        if burst:
            alternatives={"text":["baseline input","modified input"],"formula":[r"B=\sqrt",r"C=\sqrt"],
                          "figure":["line width=0.8pt","line width=1.0pt"],
                          "layout":[r"width=0.9\linewidth",r"width=0.7\linewidth"]}
            for token in alternatives[edit]:
                peers.append({**payload,"overlays":[{"filePath":str(root/name),"text":source.replace(old,token)}]})
        page.evaluate("""async ({prefix,final})=>{
          window.reply=null;window.acceptances=[];window.submitted=[];window.seenRevisions=[];
          if(prefix.length) {
            let last='';
            function observe(){
              const revs=[...new Set([...document.querySelectorAll('#pages .page:not(.phantom)')].map(e=>
                e.classList.contains('is-final')?Number(e.dataset.canonPresentedRev):
                e.dataset.prov==='1'?Number(e.dataset.provRev):0).filter(Boolean))].sort((a,b)=>a-b);
              if(revs.join()!==last){window.seenRevisions.push({at:performance.now(),revs});last=revs.join();}
              if(!window.doneObserving)requestAnimationFrame(observe);
            }
            requestAnimationFrame(observe);
          }
          const send=(p,i)=>{const at=performance.now();window.submitted.push(at);
            if(i>0) delete p.rev;
            return fetch('/edit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)})
              .then(async r=>{const reply={code:r.status,data:await r.json()};
                 window.acceptances[i]={code:r.status,rev:reply.data.srcRev,ms:performance.now()};
                 if(i===prefix.length)window.reply=reply;});};
          for(const [i,p] of prefix.entries()){send(p,i);await new Promise(r=>setTimeout(r,150));}
          window.start=performance.now();send(final,prefix.length);
        }""",{"prefix":peers,"final":payload})
        frames=[]
        evidence=(doc=="1col_boxed" and edit=="formula")
        if evidence:
            i,a,b,c,d=boxes[0]
            def save_crop(image,label):
                # All four crops use the same page coordinates, with a small context margin.
                region=image[i,max(a-12,0):min(b+12,H),max(c-12,0):min(d+12,W)]
                Image.fromarray(region).save(out/(doc+"-"+edit+"-"+mode+"-"+label+".png"))
            save_crop(before,"before")
            save_crop(exact,"reference")
        captured=False
        while True:
            lo=page.evaluate("performance.now()-window.start")
            im=snap()
            hi=page.evaluate("performance.now()-window.start")
            st=page.evaluate(STATE)
            local=region_score(im,exact,boxes)
            global_error=score(im[:len(exact)],exact,True)
            feature,stale,blank=feature_score(im,features)
            frames.append(dict(lo=round(lo,1),hi=round(hi,1),local=local,global_error=global_error,
                               count=len(st),old=region_score(im,before,boxes),feature=feature,stale_fraction=stale,blank_fraction=blank,state=st))
            if evidence and not captured and frames[-1]["old"]>0:
                save_crop(im,"first-change")
                captured=True
            if hi>=DURATION*1000:
                if evidence:
                    save_crop(im,"last")
                break
            page.wait_for_timeout(80)
        reply=page.evaluate("window.reply")
        status=fetch(base,"/status")
        return dict(doc=doc,edit=edit,configuration=mode,warm=warm,burst=burst,gates=page.evaluate("window.studyCounts()"),initial=rev,policy=opened["previewPolicy"],mode=opened["mode"],
                    expected_pages=len(exact),old_pages=len(original),boxes=boxes,local_tol=local_tol,
                    global_tol=global_tol,old_error=old_error,valid_control=threshold_ok,
                    code=reply["code"] if reply else None,replyRev=reply["data"].get("srcRev") if reply else None,
                    input_events=page.evaluate("()=>{window.doneObserving=true;return {issued:window.submitted,accepted:window.acceptances,seen:window.seenRevisions}}"),
                    finalRev=status["canonical"]["rev"],shipping=status.get("shipping"),
                    timing=status.get("lastEdit"),anchor_presented=status.get("canonicalAnchorPresentation"),
                    shipping_presented=status.get("shippingPresentation"),
                    edit_anchor_reason=reply["data"].get("canonicalAnchorRefused") if reply else None,
                    edit_fallback=reply["data"].get("previewFallback") if reply else None,frames=frames)
    finally:
        page.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--document",choices=DOCS)
    p.add_argument("--edit",choices=EDITS)
    p.add_argument("--mode",choices=MODES)
    p.add_argument("--shipping",action="store_true")
    p.add_argument("--host-defaults",action="store_true")
    p.add_argument("--warm",action="store_true")
    p.add_argument("--burst",action="store_true")
    p.add_argument("--seed",type=int,default=20261207)
    p.add_argument("--sentinels",action="store_true",help="Stratified repeat, one prespecified edit per fixture")
    p.add_argument("--references",type=Path,default=ROOT/"runs/reference-pilot-dec07")
    args=p.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    docs=[args.document] if args.document else sorted(DOCS)
    cases=[(d,e,m) for d in docs for e in ([args.edit] if args.edit else EDITS) for m in ([args.mode] if args.mode else MODES)]
    if args.sentinels:
        sentinels={"1col_plain":"text","1col_boxed":"formula","2col_plain":"layout","2col_boxed":"formula",
                   "mixed_plain":"figure","mixed_boxed":"layout"}
        cases=[(d,e,m) for d,e,m in cases if sentinels[d]==e]
    random.Random(args.seed).shuffle(cases)
    with server(out,shipping=args.shipping,host_defaults=args.host_defaults) as base, sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        refs={d:ref_pages(browser,args.references/(d+"-original")/(d+".pdf")) for d in docs}
        for doc,edit,mode in cases:
            try:
                result=trial(base,browser,doc,edit,mode,out,refs,args.references,warm=args.warm,burst=args.burst)
            except Exception as err:
                result=dict(doc=doc,edit=edit,configuration=mode,error=str(err))
            (out/(doc+"-"+edit+"-"+mode+".json")).write_text(json.dumps(result))
            print(doc,edit,mode,result.get("error",str((result.get("local_tol"),result.get("global_tol"),result.get("valid_control")))),flush=True)
            if (out/"resource-stop.txt").exists():
                break
        browser.close()


if __name__=="__main__":
    main()
