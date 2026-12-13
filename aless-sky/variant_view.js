// The pinned app supplies ensureShell() and createCanonicalImage() at runtime.
const pagesEl=document.getElementById('pages'), pageDivs=new Map(), provisionalStages=new Map();
const outerAfterEl=null, canonical={paper:{w:595.276,h:841.89}};
const usesCanonicalSurface=()=>true;
const views=[], patches=[], events=new EventSource('/events');
const connected=new Promise(resolve=>events.onopen=resolve);
let startPage, fullPresented=false;
const now=()=>performance.timeOrigin+performance.now();
async function showPages(kind,paths){
  const images=await Promise.all(paths.map(async url=>{
    const img=createCanonicalImage(url);img.src=url;await img.decode();return img;
  }));
  for(const p of patches.splice(0))p.remove();
  for(const [i,img] of images.entries()){
    const shell=ensureShell(startPage+i);
    shell.classList.remove('awaiting-canonical');shell.classList.add('is-final');
    shell.querySelector('img.canon')?.remove();shell.appendChild(img);
  }
  for(const [n,shell] of pageDivs)if(n>=startPage+images.length){shell.remove();pageDivs.delete(n);}
  if(['restart','full'].includes(kind))fullPresented=true;
  views.push([now(),kind]);
}
async function showPatch({patch,anchor,masks,followingTop,hold}){
  const img=new Image();img.src=patch.img;await img.decode();if(fullPresented)return;
  if(hold){views.push([now(),'patch-held']);return;}
  if(followingTop!=null)anchor=[anchor[0],followingTop+patch.top];else anchor[1]-=patch.pad||0;
  for(const p of patches.splice(0))p.remove();
  const sy=842/841.89;
  function box(n,top,height){
    const shell=pageDivs.get(n);if(!shell)return null;
    const d=document.createElement('div');
    Object.assign(d.style,{position:'absolute',left:0,width:'100%',top:top*sy+'px',height:height*sy+'px',
      overflow:'hidden',background:'white',zIndex:6});
    shell.append(d);patches.push(d);return d;
  }
  for(const [n,top,bottom] of masks)box(n,top,bottom-top);
  const strip=box(anchor[0],anchor[1],patch.height);
  Object.assign(img.style,{position:'absolute',width:'595px',height:'842px',top:-patch.top*sy+'px'});
  strip?.append(img);views.push([now(),'paragraph']);
}
events.onmessage=async({data})=>{
  try{
    const ev=JSON.parse(data);
    if(ev.event==='pages')await showPages(ev.kind,ev.paths);
    if(ev.event==='patch')await showPatch(ev);
    if(ev.event==='error')throw Error(ev.message);
  }catch(err){views.push([now(),'error',String(err)]);}
};
