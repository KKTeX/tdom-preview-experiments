// One process per restored trial. Reuse the pinned engine's PDF renderer,
// checkpoint selection/certification, viewer page shells, image factory and CSS.
import http from 'node:http';
import {createHash} from 'node:crypto';
import { spawn } from 'node:child_process';
import { mkdirSync,readFileSync,writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createInterface } from 'node:readline';
import { setTimeout as sleep } from 'node:timers/promises';
import { CanonicalRenderer } from '../engine/engine/checkpoint/canonical.js';
import { ShippingChain } from '../engine/engine/checkpoint/shipping.js';

if(process.env.TDOM_MAX_CHECKPOINTS!=='8')throw Error('checkpoint limit required');
const here=path.dirname(fileURLToPath(import.meta.url)), root=path.dirname(here);
const work=process.argv[2], c=JSON.parse(readFileSync(path.join(work,'config.json')));
const {arm,op,page}=c, paired=arm.startsWith('paired-'), inputs=path.join(here,'paper');
const originalPath=path.join(inputs,c.old.source+'.tex'), original=readFileSync(originalPath,'utf8');
const clock=()=>performance.timeOrigin+performance.now();
const trace=[], sockets=new Set(), assets=new Map();
let chain, worker, workerLines, zero, finished=false;
const initialPaths=[];
const renderer=new CanonicalRenderer({workDir:path.join(work,'canonical'),docDir:inputs});
const record=(event,extra={})=>trace.push({at:clock(),event,...extra});
function emit(event,body){
  record('display-request',{kind:event});
  for(const res of sockets)res.write('data: '+JSON.stringify({event,...body})+'\n\n');
}
async function pages(kind, pageCount, svg){
  const paths=await Promise.all([page,page+1].filter(n=>n<=pageCount).map(async n=>{
    const text=await svg(n);
    if(!text)throw Error('unavailable '+kind+' page '+n);
    const url='/assets/'+active+'-'+kind+'-'+n+'.svg';
    assets.set(url,text);return url;
  }));
  if(active===latest)emit('pages',{kind:active===count?kind:kind+'-'+active,paths});
}
const count=op==='burst'?c.insert.length:1;
let latest=0,active=0,doc=original,working=false,localBusy=false;
const sha=x=>createHash('sha256').update(x).digest('hex');
if(sha(original)!==c.old.sha256)throw Error('unexpected template');
function done(){
  working=false;
  if(active===count)finished=true;
  else if(active<latest)pump().catch(fail);
}
async function full(changed){
  record('full-start',{active});
  const g=await renderer.ensure(changed,active+1);
  record('full-complete',{active,passes:g.passes,engineMs:g.ms,startedAt:g.startedAt,pageCount:g.pageCount});
  if(active===latest)await pages('full',g.pageCount,n=>renderer.pageSVG(n,g.id));done();
}
function fail(err){record('error',{error:String(err)});emit('error',{message:String(err)});}
async function prepare(){
  const old=await renderer.ensure(original,1);
  for(const n of [page,page+1].filter(n=>n<=old.pageCount)){
    const url='/assets/initial-'+n+'.svg';
    assets.set(url,await renderer.pageSVG(n,old.id));initialPaths.push(url);
  }
  if((arm==='paragraph'||paired)){
    await warm(0);
  }
  if(arm==='restart'){
    chain=new ShippingChain({workDir:path.join(work,'shipping'),docDir:inputs,checkpointBudget:()=>8,waveCutoffMs:()=>c.length===500?60000:c.length===100?15000:5000});
    chain.rejoin=false;
    chain.onBaselineOutcome=e=>record('baseline-outcome',{outcome:e.outcome,reason:e.failureClass});
    await chain.open(original,{seedFiles:{aux:readFileSync(path.join(root,'runs/sky/reference',c.old.source+'.aux'),'utf8')},labelSeed:[]});
    const timeout=clock()+100000;
    while(!chain.err&&!chain.info().waveReady&&!trace.some(e=>e.event==='baseline-outcome'&&e.outcome!=='CERTIFIED')&&clock()<timeout)await sleep(20);
    if(!chain.publishedPdf){record('baseline-unavailable',{reason:chain.err?.message||chain.lastRejectReason||'baseline-timeout'});await chain.close();chain=null;}
    else record('checkpoint-set',{pages:chain.info().checkpointPages,ships:chain.ships.map(s=>[s.page,s.nline])});
  }
}
async function warm(k){
    const local=path.join(work,'local'+k);mkdirSync(local);
    worker=spawn(process.env.ALESS_PYTHON,[path.join(here,'fragment_worker.py'),local,originalPath,op],{stdio:['pipe','pipe','inherit']});
    workerLines=createInterface({input:worker.stdout})[Symbol.asyncIterator]();
    if((await workerLines.next()).value!=='READY')throw Error('fragment did not warm');
}
async function patchLoop(){
  localBusy=true;
  let rev=latest;
  while(!finished){
    rev=latest;
    worker.stdin.end(JSON.stringify({changed:doc,offset:c.offset,paired})+'\n');
    const line=await workerLines.next();
    if(line.done)throw Error('fragment worker lost');
    const patch=JSON.parse(line.value);
    let shift=null;
    if(paired)shift=arm==='paired-old'?c.old.following_math[1][1]-patch.followingTop:c.old.previous[1][1]-patch.previous;
    record('paragraph-ready',{rev,assetSha256:sha(patch.img),top:patch.top,height:patch.height,shift,anchor:c.anchor,masks:c.masks});
    if(!finished && rev===latest)emit('patch',{patch,anchor:c.anchor,masks:c.masks,followingTop:shift,hold:arm==='paired-hold'});
    else record('late-patch',{rev});
    if(rev===count)break;
    await warm(rev);
    if(latest===rev)break;
  }
  localBusy=false;
}
async function apply(edit){
  if(edit.rev!==latest+1||latest===count)throw Error('invalid revision');
  doc=doc.slice(0,edit.start)+edit.text+doc.slice(edit.end);
  latest++;if(!zero)zero=clock();record('accepted',{rev:latest});
  if(latest===count&&sha(doc)!==c.new.sha256)throw Error('unexpected destination');
  if((arm==='paragraph'||paired)&&!localBusy)patchLoop().catch(fail);
  if(!working)await pump();
}
async function pump(){
  working=true;active=latest;const changed=doc;
  if(arm==='restart'&&chain){
    const info=chain.info(),ships=chain.ships.slice();
    const allowed=k=>original.slice(0,c.offset)+c.insert.slice(0,k)+original.slice(c.end);
    globalThis.skyPair=count===1?[c.old.sha256,c.new.sha256]:
      (sha(allowed(count))===c.new.sha256 && changed===allowed(active) &&
       Array.from({length:active},(_,k)=>allowed(k)).includes(chain.source) ? [sha(chain.source),sha(changed)] : null);
    const decision=chain.resume(changed);
    const boundary=decision.fromPage===undefined?null:decision.fromPage-1;
    const unit=boundary===0?0:ships.find(s=>s.page===boundary)?.nline;
    record('restart-decision',{active,...decision,checkpointPages:info.checkpointPages,boundary,consumedUnits:unit,unitDistance:unit==null?null:decision.firstChanged-unit,pageDistance:boundary===null?null:page-1-boundary});
    if(decision.mode==='resumed'){
      let fallback=false,issued=false;
      const fallbackToFull=reason=>{
        if(fallback||issued)return;
        fallback=true;record('fallback',{reason});full(changed).catch(fail);
      };
      chain.onDone=e=>record('restart-eof',{gen:e.gen,pages:e.pages});
      chain.onWave=e=>{
        if(fallback)return;
        issued=true;record('wave',{gen:e.gen,pages:e.pages.length,fromPage:e.fromPage});
        pages('restart',e.pages.length,n=>chain.pageSVG(n)).then(()=>{
          if(active===count)writeFileSync(path.join(work,'replay.pdf'),readFileSync(chain.publishedPdf));done();
        }).catch(err=>{
          issued=false;fallbackToFull(String(err));
        });
      };
      chain.onWaveOutcome=e=>{record('wave-outcome',e);if(e.outcome==='rejected'||e.outcome==='missed')fallbackToFull(e.reason||e.outcome);};
      // No certificate: request full output when the engine's replay budget expires.
      setTimeout(()=>fallbackToFull(chain?.lastRejectReason||'no-certified-wave'),chain.waveCutoffMs()+120).unref();
      return;
    }
    record('fallback',{reason:decision.reason||decision.mode});
  }else if(arm==='restart')record('fallback',{reason:'no-initial-checkpoint'});
  await full(changed);
}
const app=readFileSync(path.join(root,'engine/web/app.js'),'utf8');
function viewerFunction(name){
  const start=app.indexOf('function '+name+'('),end=app.indexOf('\n}',start);
  if(start<0||end<0)throw Error('missing viewer function '+name);
  return app.slice(start,end+2);
}
const viewer=readFileSync(path.join(here,'variant_view.js'),'utf8')+'\n'+['ensureShell','createCanonicalImage'].map(viewerFunction).join('\n');
const style=readFileSync(path.join(root,'engine/web/style.css'));
const server=http.createServer(async(req,res)=>{
  try{
    if(req.url==='/events'){res.writeHead(200,{'Content-Type':'text/event-stream'});res.write(':connected\n\n');sockets.add(res);req.on('close',()=>sockets.delete(res));return;}
    if(req.url==='/edit'){let body='';for await(const part of req)body+=part;apply(JSON.parse(body)).catch(fail);res.end(JSON.stringify({zero:clock()}));return;}
    if(req.url==='/initial'){res.end(JSON.stringify(initialPaths));return;}
    if(req.url==='/trace'){res.end(JSON.stringify({zero,trace,finished,max_saved:globalThis.alessMaxSaved,compile:globalThis.alessCompile}));return;}
    if(req.url==='/style.css'){res.setHeader('Content-Type','text/css');res.end(style);return;}
    if(req.url==='/view.js'){res.setHeader('Content-Type','text/javascript');res.end(viewer);return;}
    if(assets.has(req.url)){res.setHeader('Content-Type','image/svg+xml');res.end(assets.get(req.url));return;}
    res.setHeader('Content-Type','text/html');res.end('<!doctype html><meta charset=utf-8><link rel=stylesheet href=/style.css><div id=pages></div><script src=/view.js></script>');
  }catch(err){res.statusCode=500;res.end(String(err));}
});
let closing=false;
async function end(){
  if(closing)return;closing=true;
  for(const r of sockets)r.end();
  server.close();worker?.kill();renderer.dispose();if(chain)await chain.close();process.exit(0);
}
process.on('SIGTERM',end);process.on('SIGINT',end);
await prepare();
server.listen(0,'127.0.0.1',()=>writeFileSync(path.join(work,'port'),String(server.address().port)));
