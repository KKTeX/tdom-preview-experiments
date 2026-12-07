// Installed by the experimental browser driver after the native app loads.
const study = {mode:'full', original:new Map(), cached:new Map(), held:0, frozen:0, admitted:0};
const transparentArt='data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/%3E';
window.studyArm = async function(mode) {
  for (const dl of provisionalDisplayLists.values()) {
    for (const cmd of dl.commands) {
      if (cmd.op!=='chunk'||study.original.has(cmd.chunk)) continue;
      study.original.set(cmd.chunk,cmd.cv);
      if (mode==='no-patch') {
        const response=await fetch(chunkImageSrc(cmd));
        if(response.ok) study.cached.set(cmd.chunk,URL.createObjectURL(await response.blob()));
      }
    }
  }
  study.mode=mode;
};
window.studyCounts=()=>({held:study.held,frozen:study.frozen,admitted:study.admitted});
