// MV3 service worker (module). Holds config + the local access credential (in chrome.storage, never
// in the content script / page), and runs the fail-closed gate. The content script only ever receives
// a decision — never the credential, never a raw-send path.
import { gate, release, autoMask, restore } from './core.js';

const DEFAULTS = { base: 'http://127.0.0.1:8765', provider: 'ChatGPT', mode: 'auto' };

async function settings() {
  const s = await chrome.storage.local.get(['base', 'token', 'provider', 'mode']);
  return {
    base: s.base || DEFAULTS.base,
    cred: s.token || '',
    provider: s.provider || DEFAULTS.provider,
    mode: s.mode || DEFAULTS.mode,     // 'auto' = silent; 'review' = confirm each send
  };
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  (async () => {
    const s = await settings();
    if (!s.cred) return reply({ allow: false, reason: 'not_configured' });   // no credential → fail closed
    const common = { base: s.base, token: s.cred };
    if (msg.type === 'mask') {                 // silent auto-mask (prepare+release)
      reply(await autoMask(fetch, { ...common, text: msg.text, provider: s.provider }));
    } else if (msg.type === 'gate') {          // review mode step 1
      reply(await gate(fetch, { ...common, text: msg.text, provider: s.provider }));
    } else if (msg.type === 'release') {       // review mode step 2
      reply(await release(fetch, { ...common, caseId: msg.caseId, reviewId: msg.reviewId }));
    } else if (msg.type === 'restore') {       // inbound un-scrub of a reply
      reply(await restore(fetch, { ...common, caseId: msg.caseId, text: msg.text }));
    } else if (msg.type === 'mode') {
      reply({ mode: s.mode });
    } else {
      reply({ allow: false, reason: 'unknown_message' });
    }
  })();
  return true;   // async reply
});
