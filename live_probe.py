# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Probe the pinned engine and its Chrome embed viewer with the original project tree."""
import argparse
import contextlib
import json
import os
import signal
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from prepare import ROOT, DOCS, EDITS
from monitor import sample


def fetch(base, route, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    with urllib.request.urlopen(urllib.request.Request(base + route, body, {"Content-Type":"application/json"}), timeout=120) as response:
        return json.load(response)


@contextlib.contextmanager
def server(out, shipping=False, host_defaults=False):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, PORT=str(port), TDOM_WORKDIR=str(out/"engine-work"),
               TDOM_MAX_CHECKPOINTS="8", TDOM_RENDER_CONCURRENCY="1", TDOM_SAMPLE="demo-lua.tex", TDOM_SHIP="1" if (shipping or host_defaults) else "0",
               TDOM_SHIP_PRIVATE_PDF="1", TDOM_CANONICAL_ANCHOR="1" if host_defaults else "0")
    stop = threading.Event()
    with (out/"server.log").open("w") as log:
        proc = subprocess.Popen(["node","--import",str(ROOT/"trial_hooks.mjs"),"server.js"], cwd=ROOT/"engine", env=env, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True)
        def watch():
            while not stop.wait(1) and proc.poll() is None:
                count,total,rss=sample(proc.pid)
                if rss>=8*1024**2 or count>=30:
                    (out/"resource-stop.txt").write_text(f"Owned TeX {count}, tree RSS {rss} KiB; system TeX {total}.\n")
                    proc.terminate()
                    return
        t = threading.Thread(target=watch,daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            end=time.monotonic()+100
            while time.monotonic()<end and proc.poll() is None:
                try:
                    fetch(base,"/status")
                    break
                except OSError:
                    time.sleep(.3)
            else:
                raise RuntimeError("Engine failed to start")
            yield base
        finally:
            stop.set()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    pass
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            t.join()


def probe(doc,edit,out):
    out.mkdir(parents=True,exist_ok=False)
    root = ROOT/"fixtures"
    target=root/(doc+".tex")
    name,old,new=EDITS[edit]
    child=(root/name).read_text()
    assert child.count(old)==1
    with server(out) as base, sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome", headless=True)
        page=browser.new_page(viewport={"width":900,"height":1200},device_scale_factor=1)
        report=fetch(base,"/open",{"text":target.read_text(),"filePath":str(target),"projectRoot":str(root)})
        page.goto(base+"/?embed=1&theme=light",wait_until="domcontentloaded")
        initial=report["report"]["srcRev"]
        pages=page.locator(".page[data-page]")
        def state():
            return pages.evaluate_all("""els=>els.map(e=>({page:e.dataset.page,cls:e.className,prov:e.dataset.provRev,canon:e.querySelector('img.canon')?.dataset.canonRev,src:e.querySelector('img.canon')?.getAttribute('src')?.slice(0,100)}))""")
        start=time.monotonic()
        while time.monotonic()-start<35:
            s=fetch(base,"/status")
            if s["canonical"].get("rev")==initial and not s["busy"] and any("is-final" in p["cls"] for p in state()):
                break
            time.sleep(.25)
        (out/"before.json").write_text(json.dumps({"status":s,"pages":state()}))
        page.screenshot(path=out/"before.png")
        payload={"start":0,"end":0,"text":"","rev":initial,"overlays":[{"filePath":str(root/name),"text":child.replace(old,new)}]}
        page.evaluate("""payload=>{window.editStart=performance.now();window.editReply=null;fetch('/edit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}).then(async r=>window.editReply={status:r.status,data:await r.json()});}""",payload)
        rows=[]
        while True:
            elapsed=page.evaluate("performance.now()-window.editStart")
            rows.append({"ms":round(elapsed,1),"pages":state()})
            if elapsed>=12000:
                break
            page.wait_for_timeout(100)
        page.screenshot(path=out/"after.png")
        reply=page.evaluate("window.editReply")
        final=fetch(base,"/status")
        (out/"trace.json").write_text(json.dumps({"document":doc,"edit":edit,"initial":initial,"reply":reply,"frames":rows,"final":final},ensure_ascii=False))
        browser.close()
        print(doc,edit,s["mode"],s["previewPolicy"],final["srcRev"],final["canonical"].get("rev"),rows[-1],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("document",choices=DOCS)
    p.add_argument("edit",choices=EDITS)
    p.add_argument("directory",type=Path)
    a=p.parse_args()
    probe(a.document,a.edit,a.directory.resolve())
