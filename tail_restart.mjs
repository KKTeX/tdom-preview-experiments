// Addressable root-text positive controls on the two mixed-layout fixtures.
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {cpSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import path from 'node:path';
import {setTimeout as sleep} from 'node:timers/promises';
import {ShippingChain} from './engine/engine/checkpoint/shipping.js';

if (process.env.TDOM_MAX_CHECKPOINTS!=='8') throw Error('Run with TDOM_MAX_CHECKPOINTS=8.');
const output=path.resolve(process.argv[2]);
mkdirSync(output,{recursive:false});
const records=[];
function digest(data){return createHash('sha256').update(data).digest('hex');}
function pages(pdf){
  const n=Number(execFileSync('pdfinfo',[pdf],{encoding:'utf8'}).match(/^Pages:\s+(\d+)/m)[1]);
  return Array.from({length:n},(_,i)=>digest(execFileSync('pdftoppm',['-r','144','-f',String(i+1),'-l',String(i+1),pdf],{maxBuffer:16*1024*1024})));
}
async function completed(chain) {
  const end=performance.now()+60000;
  while(!chain.err && (!chain.done||!chain.info().waveReady) && performance.now()<end) await sleep(15);
  if(chain.err)throw chain.err;
  if(!chain.done||!chain.info().waveReady)throw Error('Timeout waiting for completed shipping wave');
}
for(const name of ['mixed_plain','mixed_boxed']){
  const data={document:name};
  const root=path.join(output,name);
  cpSync('fixtures',root,{recursive:true});
  const input=readFileSync(path.join(root,name+'.tex'),'utf8');
  const tail=readFileSync(path.join(root,'mixed-ending.tex'),'utf8');
  const original=input.replace('\\input{mixed-ending.tex}',tail);
  const next=original.replace('a final content check','a final consistency check');
  if(input===original||original===next)throw Error('Missing edit site');
  const ref={};
  for(const [version,text] of [['before',original],['after',next]]){
    const dir=path.join(root,'reference-'+version);
    cpSync('fixtures',dir,{recursive:true});
    writeFileSync(path.join(dir,'main.tex'),text);
    const start=performance.now();
    execFileSync('latexmk',['-lualatex','-halt-on-error','-interaction=nonstopmode','main.tex'],{cwd:dir,stdio:'ignore'});
    data[version+'FreshMs']=Math.round(performance.now()-start);
    ref[version]=pages(path.join(dir,'main.pdf'));
  }
  const pinnedOriginal=pages(path.resolve('runs/reference-pilot-dec07',name+'-original',name+'.pdf'));
  data.inlinePreservesOriginal=JSON.stringify(pinnedOriginal)===JSON.stringify(ref.before);
  const beforeDir=path.join(root,'reference-before');
  const aux=readFileSync(path.join(beforeDir,'main.aux'),'utf8');
  const labelSeed=[...aux.matchAll(/\\newlabel\{([^}]+)\}\{\{([^{}]*)\}/g)].map(m=>[m[1],m[2]]);
  const chain=new ShippingChain({workDir:path.join(root,'work'),docDir:root});
  try{
    await chain.open(original,{labelSeed,seedFiles:{aux}});
    await completed(chain);
    const initial=pages(chain.publishedPdf);
    data.initialMatches=JSON.stringify(initial)===JSON.stringify(ref.before);
    const start=performance.now();
    const result=chain.resume(next);
    data.admission=result;
    if(result.mode==='resumed'){
      await completed(chain);
      data.waveMs=Math.round(performance.now()-start);
      const resultPages=pages(chain.publishedPdf);
      data.actualPages=resultPages.length;
      data.expectedPages=ref.after.length;
      data.pageMatches=ref.after.map((hash,i)=>resultPages[i]===hash);
    }
  }catch(error){data.error=String(error);}
  finally{await chain.close();}
  records.push(data);
  writeFileSync(path.join(output,'tail-restart.json'),JSON.stringify(records,null,2)+'\n');
}
