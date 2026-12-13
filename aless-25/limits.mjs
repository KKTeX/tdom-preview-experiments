// Experiment-only adapters for the pinned checkout. Every unique saved peer
// consumes one slot, including an edit pin. An executing TeX job is not a saved state.
import {registerHooks} from 'node:module';
import {appendFileSync} from 'node:fs';
if(process.env.TDOM_MAX_CHECKPOINTS!=='8')throw Error('eight saved-state slots required');
globalThis.alessMaxSaved=0;
globalThis.alessSave=(engine,idx,peer,shipping=false)=>{
  const map=engine.checkpoints;
  const existing=new Set([...map].filter(([i])=>i!==idx).map(([,p])=>p));
  if(!existing.has(peer)&&existing.size>=8){
    if(shipping){
      const old=engine.checkpointBudget;
      engine.checkpointBudget=()=>7;
      try{engine.trimCheckpoints();}finally{engine.checkpointBudget=old;}
    }else{
      const preferred=new Set([...(engine.editHold??[]),...(engine.renderHold?.keys()??[])]);
      const pinned=new Set([0,idx,
        engine.walkAt,engine.typesetAt,engine.rescueCursor,engine.pendingChain?.from]);
      const protectedPeers=new Set([...pinned].map(i=>map.get(i)));
      protectedPeers.add(engine.jobInput);
      for(const owner of engine.activeResidentRenderCheckpoints?.values()??[])protectedPeers.add(owner.peer);
      const eligible=[...map].filter(([,p])=>!protectedPeers.has(p));
      eligible.sort(([a],[b])=>Number(preferred.has(a))-Number(preferred.has(b)) || Math.abs(b-idx)-Math.abs(a-idx));
      const victim=eligible[0]?.[1];
      if(victim){
        for(const [i,p] of map)if(p===victim)map.delete(i);
        victim.send('DIE\n');
        if(victim.pid)engine.dyingPids?.add(victim.pid);
      }
    }
  }
  const count=new Set([...map].filter(([i])=>i!==idx).map(([,p])=>p).concat([peer])).size;
  if(count>8)throw Error('saved-state cap: no free optional checkpoint');
  map.set(idx,peer);globalThis.alessMaxSaved=Math.max(globalThis.alessMaxSaved,count);
};
globalThis.alessCompile=[];
globalThis.alessCompileEnd=(rev,passes)=>{
  const record={epoch:performance.timeOrigin+performance.now(),rev,passes};
  globalThis.alessCompile.push(record);
  if(process.env.ALESS_COMPILE_LOG)appendFileSync(process.env.ALESS_COMPILE_LOG,JSON.stringify(record)+'\n');
};
registerHooks({load(url,ctx,next){
  const result=next(url,ctx);
  const ops=[
    ['/checkpoint/peer-message.js','engine.checkpoints.set(0, peer);','globalThis.alessSave(engine,0,peer);'],
    ['/checkpoint/peer-message.js','engine.checkpoints.set(msg.idx, peer);','globalThis.alessSave(engine,msg.idx,peer);'],
    ['/checkpoint/name-run.js','engine.checkpoints.set(idx + 1, kept.output);','globalThis.alessSave(engine,idx+1,kept.output);'],
    ['/checkpoint/shipping.js','this.checkpoints.set(peer.idx, peer);','globalThis.alessSave(this,peer.idx,peer,true);'],
    ['/checkpoint/canonical.js','// keep the PDF under a per-compile name:', 'globalThis.alessCompileEnd(rev,passes);\n    // keep the PDF under a per-compile name:'],
    ['/server.js','checkpointBudget: engine.maxCheckpoints ?? null,','checkpointBudget: engine.maxCheckpoints ?? null, alessMaxSaved:globalThis.alessMaxSaved,']
  ].filter(o=>url.endsWith(o[0]));
  if(!ops.length)return result;
  let source=String(result.source);
  for(const [,a,b] of ops){
    if(source.split(a).length!==2)throw Error('pinned source changed: '+a);
    source=source.replace(a,b);
  }
  return {...result,source};
}});
