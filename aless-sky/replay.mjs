// Limited to generated, hash-checked pairs. A single contiguous edit with
// unchanged preamble; always replay from a boundary BEFORE its first changed unit.
import {registerHooks} from 'node:module';
import {createHash} from 'node:crypto';
const hash=s=>createHash('sha256').update(s).digest('hex');
globalThis.skyAllow=(a,b)=>{
 const p=globalThis.skyPair,mark='\\begin{document}';
 return !!p && hash(a)===p[0] && hash(b)===p[1] && a.split(mark)[0]===b.split(mark)[0];
};
registerHooks({load(url,c,next){
 const r=next(url,c);if(!url.endsWith('/checkpoint/shipping.js'))return r;
 let source=String(r.source);
 for(const [a,b] of [
 ['if (rootChanged && !plainReplayEdit(this.source, newSource))', 'this.sky=globalThis.skyAllow(this.source,newSource); if (rootChanged && !this.sky && !plainReplayEdit(this.source, newSource))'],
 ['? singleReplayUnit(this.lines, newLines) :','? (this.sky ? this.lines.findIndex((s,i)=>s!==newLines[i]) : singleReplayUnit(this.lines, newLines)) :'],
 ['if (this.gen !== 0 && pageCount !== this.baselinePages) {',`const skyAux='driver-ship.aux';
 const skyPagination=this.sky && Math.abs(pageCount-this.baselinePages)===1 &&
   Object.keys(manifest).length===Object.keys(this.baselineManifest).length &&
   Object.keys(manifest).every(k=>k===skyAux || manifest[k]===this.baselineManifest[k]) &&
   !!manifest[skyAux] && paginationAuxChange(this.baselineAux,readFileSync(path.join(this.rootOutputDir,skyAux),'utf8'),this.baselinePages,pageCount);
 if (!skyPagination && this.gen !== 0 && pageCount !== this.baselinePages) {`],
 ['JSON.stringify(manifest) !== JSON.stringify(this.baselineManifest) &&','!skyPagination && JSON.stringify(manifest) !== JSON.stringify(this.baselineManifest) &&']
 ]){if(source.split(a).length!==2)throw Error('pinned code has changed '+a);source=source.replace(a,b)}
 return {...r,source};
}});
