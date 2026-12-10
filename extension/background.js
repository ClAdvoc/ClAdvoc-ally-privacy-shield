// MV3 service worker (module). Holds config + the local access credential (in chrome.storage, never
// in the content script / page), and runs the fail-closed gate. The content script only ever receives
// a decision — {allow:false,...} or {allow:true, payload} — never the credential, never a raw-send path.
import { gate, release } from './core.js';

const DEFAULTS = { base: 'http://127.0.0.1:8765', provider: 'ChatGPT' };

async function settings() {
  const s = await chrome.storage.local.get(['base', 'token', 'provider']);
  return { base: s.base || DEFAULTS.base, cred: s.token || '', provider: s.provider || DEFAULTS.provider };
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  (async () => {
    const s = await settings();
    if (!s.cred) return reply({ allow: false, reason: 'not_configured' });   // no credential → fail closed
    const common = { base: s.base, token: s.cred };
    if (msg.type === 'gate') {
      reply(await gate(fetch, { ...common, text: msg.text, provider: s.provider }));
    } else if (msg.type === 'release') {
      reply(await release(fetch, { ...common, caseId: msg.caseId, reviewId: msg.reviewId }));
    } else {
      reply({ allow: false, reason: 'unknown_message' });
    }
  })();
  return true;   // async reply
});
