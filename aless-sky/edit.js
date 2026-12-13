async e=>{
 window.issue=performance.timeOrigin+performance.now();window.reply=null;window.keys=[];
 const count=e.burst?e.text.length:1;
 for(let j=0;j<count;j++){
   if(j)await new Promise(res=>setTimeout(res,Math.max(0,window.issue+j*100-performance.timeOrigin-performance.now())));
   const t=performance.timeOrigin+performance.now();
   const a=await fetch('/edit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rev:e.rev+j,start:e.start+j,end:e.end+j,text:e.burst?e.text[j]:e.text})});
   const value=await a.json();
   window.keys.push([t,performance.timeOrigin+performance.now(),a.status,value.srcRev,value.zero]);
   window.reply=[a.status,value];
 }
}
