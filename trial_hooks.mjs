// Research-only hooks for the pinned source. The engine checkout is unchanged.
import { registerHooks } from 'node:module';
function insert(source, at, extra) {
  if (source.split(at).length !== 2) throw Error('Unexpected pinned source: '+at);
  return source.replace(at, at+'\n'+extra);
}
registerHooks({load(url, context, next) {
  const result=next(url, context);
  if (!url.endsWith('/server.js') && !url.endsWith('/checkpoint/canonical.js')) return result;
  let s=String(result.source);
  if (url.endsWith('/server.js')) {
    s=insert(s,"if (req.method === 'POST' && url.pathname === '/open') {",
      "globalThis.studyMode = 'full'; delete process.env.TDOM_NO_RENDER; delete process.env.TDOM_NO_CANONICAL;");
    s=insert(s,"async function runEdit(body, receivedAt = performance.now()) {",
      `globalThis.studyMode = body.studyMode || 'full';
       if (['no-patch','canonical-only'].includes(globalThis.studyMode)) process.env.TDOM_NO_RENDER='1';
       if (globalThis.studyMode==='no-canonical') process.env.TDOM_NO_CANONICAL='1';`);
  } else {
    s=insert(s,'async ensure(source, rev) {',
      "if (globalThis.studyMode==='no-canonical' && this.last) return this.last;");
  }
  return {...result,source:s};
}});
