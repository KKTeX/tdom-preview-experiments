// Node's epoch-adjusted monotonic time can be aligned to performance.timeOrigin + now in Chrome.
import { registerHooks } from 'node:module';
import { appendFileSync } from 'node:fs';
globalThis.recordAlessAcceptance = rev => {
  const epoch = performance.timeOrigin + performance.now();
  appendFileSync(process.env.ALESS_ACCEPT_LOG, JSON.stringify({rev, epoch}) + '\n');
};
registerHooks({load(url, context, next) {
  const result = next(url, context);
  if (!url.endsWith('/server.js')) return result;
  const anchor = 'const rootChanged = next !== current;';
  const s = String(result.source);
  if (s.split(anchor).length !== 2) throw Error('Pinned runEdit anchor changed');
  return {...result, source:s.replace(anchor,anchor+'\nif(rootChanged) globalThis.recordAlessAcceptance(engine.srcRev+1);')};
}});
