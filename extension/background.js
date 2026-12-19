// MV3 service worker (module). Self-contained (Option A): the masking that used to run in the
// local Python boundary now runs in-process via detector.js — NO engine, NO port 8765, NO access
// token. The content script still only ever receives a decision + the masked payload, never the
// original mapping (that stays in chrome.storage.local, keyed by case, for inbound restore).
//
// Fail-closed (ADR-001): a Blocked result or any unexpected error returns {allow:false}. There is
// no path that forwards the original text.
import { sanitize, restoreText, Blocked } from './detector.js';

const DEFAULTS = { provider: 'ChatGPT', mode: 'auto' };
const MAP_PREFIX = 'map_';
const MAX_CASES = 50;              // keep the newest N case mappings; prune the rest

async function settings() {
  const s = await chrome.storage.local.get(['provider', 'mode']);
  return { provider: s.provider || DEFAULTS.provider, mode: s.mode || DEFAULTS.mode };
}

function newCaseId() {
  const b = new Uint8Array(8);
  crypto.getRandomValues(b);
  return 'c_' + [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
}

// Persist a case's token->original mapping (+ candidate for review release), newest-first, pruned.
async function storeCase(caseId, mapping, candidate, counts) {
  const idx = (await chrome.storage.local.get('caseIndex')).caseIndex || [];
  idx.push(caseId);
  const drop = idx.splice(0, Math.max(0, idx.length - MAX_CASES));
  const set = { caseIndex: idx };
  set[MAP_PREFIX + caseId] = { mapping, candidate, counts };
  await chrome.storage.local.set(set);
  if (drop.length) await chrome.storage.local.remove(drop.map((c) => MAP_PREFIX + c));
}

async function getCase(caseId) {
  return (await chrome.storage.local.get(MAP_PREFIX + caseId))[MAP_PREFIX + caseId] || null;
}

// Run the detector; return a uniform decision. reason carries the block classes for the toast.
async function mask(text) {
  try {
    const { candidate, counts, mapping } = sanitize(text, []);
    const caseId = newCaseId();
    await storeCase(caseId, mapping, candidate, counts);
    return { allow: true, payload: candidate, caseId, counts };
  } catch (e) {
    if (e instanceof Blocked) return { allow: false, reason: 'blocked:' + e.reasons.join(',') };
    return { allow: false, reason: 'error' };     // fail closed on anything unexpected
  }
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  (async () => {
    const s = await settings();
    if (msg.type === 'mode') return reply({ mode: s.mode });

    if (msg.type === 'mask') {                              // auto (silent): prepare + release in one
      return reply(await mask(msg.text));
    }
    if (msg.type === 'gate') {                              // review step 1: compute + hold candidate
      const r = await mask(msg.text);
      if (!r.allow) return reply({ review: false, reason: r.reason });
      return reply({ review: true, caseId: r.caseId, reviewId: r.caseId, candidate: r.payload, counts: r.counts });
    }
    if (msg.type === 'release') {                           // review step 2: release held candidate
      const c = await getCase(msg.caseId);
      if (!c || typeof c.candidate !== 'string') return reply({ allow: false, reason: 'no_case' });
      return reply({ allow: true, payload: c.candidate });
    }
    if (msg.type === 'restore') {                           // inbound un-scrub of a reply (local only)
      const c = await getCase(msg.caseId);
      if (!c || !c.mapping) return reply({ ok: false, reason: 'no_case' });
      return reply({ ok: true, text: restoreText(msg.text, c.mapping) });
    }
    return reply({ allow: false, reason: 'unknown_message' });
  })();
  return true;   // async reply
});
