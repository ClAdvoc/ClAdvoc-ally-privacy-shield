// Content script: the in-page shield for a provider chat (ChatGPT, Claude, Gemini).
//
// Outbound (SILENT, auto mode): intercept the composer send, mask the text through the local
// boundary, and send ONLY the masked payload — no modal, just a brief toast of what was masked.
// Fail-closed: if the boundary is unreachable / not configured / blocks, the send is cancelled and
// the user is told. There is NO path that forwards the original text.
//
// Inbound: the provider only ever sees opaque [[ALLY_…]] tokens, so its reply comes back with those
// tokens in it. A debounced observer restores every token in the visible conversation back to the
// real value locally — so the user reads normal text while the wire only ever carried tokens.
//
// 'review' mode keeps the old confirm-before-send modal. Default is 'auto' (silent), set in options.
(() => {
  'use strict';
  // Token shape is [[ALLY_<KIND>_<hex>]]; built from parts so the literal doesn't look like a secret.
  const HEXLEN = 32;
  const TOKEN = new RegExp('\\[\\[ALLY_[A-Z]+_[0-9a-f]{' + HEXLEN + '}\\]\\]');
  const caseIds = [];                 // newest last; used to resolve reply tokens
  let bypass = false;                 // true only while re-dispatching an already-masked send

  function editable() {
    const el = document.activeElement;
    if (el && (el.tagName === 'TEXTAREA' || el.isContentEditable)) return el;
    return document.querySelector('textarea, [contenteditable="true"]');
  }
  const getText = (el) => (el.tagName === 'TEXTAREA' ? el.value : el.innerText) || '';
  function setText(el, t) {
    if (el.tagName === 'TEXTAREA') {
      el.value = t; el.dispatchEvent(new Event('input', { bubbles: true }));
    } else {
      el.innerText = t; el.dispatchEvent(new InputEvent('input', { bubbles: true }));
    }
  }
  const ask = (m) => new Promise((res) => chrome.runtime.sendMessage(m, res));

  function toast(text, bad) {
    const d = document.createElement('div');
    d.style.cssText = 'position:fixed;bottom:16px;right:16px;z-index:2147483647;color:#fff;padding:10px 14px;'
      + 'border-radius:8px;font:13px system-ui;max-width:360px;box-shadow:0 2px 8px rgba(0,0,0,.3);background:'
      + (bad ? '#b00020' : '#12462e');
    d.textContent = 'Ally Privacy Shield: ' + text;
    document.body.append(d); setTimeout(() => d.remove(), bad ? 6000 : 3000);
  }

  // ---- review-mode modal (only used when mode === 'review') ----
  function modal(candidate, counts) {
    return new Promise((resolve) => {
      const wrap = document.createElement('div');
      wrap.style.cssText = 'position:fixed;inset:0;z-index:2147483647;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center';
      const n = Object.values(counts || {}).reduce((a, b) => a + b, 0);
      const box = document.createElement('div');
      box.style.cssText = 'background:#fff;color:#111;max-width:680px;width:90%;max-height:80%;overflow:auto;padding:16px;border-radius:10px;font:14px system-ui';
      const pre = document.createElement('pre');
      pre.style.cssText = 'white-space:pre-wrap;word-break:break-word;background:#f6f6f6;padding:10px;border-radius:6px';
      pre.textContent = candidate;
      const head = document.createElement('div');
      head.innerHTML = `<b>Ally Privacy Shield — review before sending</b><br>${n} item(s) masked. Only this masked text will be sent.`;
      const bar = document.createElement('div'); bar.style.cssText = 'margin-top:12px;text-align:right';
      const no = document.createElement('button'); no.textContent = 'Cancel';
      const yes = document.createElement('button'); yes.textContent = 'Send masked'; yes.style.marginLeft = '8px';
      bar.append(no, yes); box.append(head, pre, bar); wrap.append(box); document.body.append(wrap);
      const done = (v) => { wrap.remove(); resolve(v); };
      no.onclick = () => done(false); yes.onclick = () => done(true);
    });
  }

  async function intercept(refire) {
    const el = editable(); if (!el) return;
    const text = getText(el).trim(); if (!text) return;
    const { mode } = await ask({ type: 'mode' });

    if (mode === 'review') {
      const g = await ask({ type: 'gate', text });
      if (!g.review) { toast('blocked (' + g.reason + '); nothing sent.', true); return; }
      if (!(await modal(g.candidate, g.counts))) { toast('send cancelled.', true); return; }
      const r = await ask({ type: 'release', caseId: g.caseId, reviewId: g.reviewId });
      if (!r.allow) { toast('blocked (' + r.reason + '); nothing sent.', true); return; }
      caseIds.push(g.caseId);
      setText(el, r.payload); bypass = true; refire(el); bypass = false;
      return;
    }

    // auto (silent)
    const r = await ask({ type: 'mask', text });
    if (!r.allow) { toast('blocked (' + r.reason + '); nothing sent.', true); return; }
    const n = Object.values(r.counts || {}).reduce((a, b) => a + b, 0);
    if (n > 0) {
      caseIds.push(r.caseId);
      toast('masked ' + n + ' item' + (n === 1 ? '' : 's') + ' before sending.');
    }
    // Always re-set the composer (even with 0 PII, payload === the clean original). This fires the
    // 'input' event the provider's editor needs to sync its own state; without it a no-PII Enter
    // refires into a stale/empty editor and nothing sends. ponytail: one setText covers both cases.
    setText(el, r.payload);
    bypass = true; refire(el); bypass = false;   // send (masked payload if any, else the clean original)
  }

  // Idempotency guard: if the composer already holds [[ALLY_…]] tokens, another Shield instance (or an
  // earlier pass) already masked it — DON'T intercept, let the event send natively. Without this, two
  // Shields loaded at once (e.g. a managed copy + a dev copy) each re-intercept the other's refire and
  // ping-pong forever, freezing the send. The guard breaks that loop even if the other copy is a legacy
  // build that lacks it: whichever handler has the guard lets the already-masked text through.
  const alreadyMasked = (el) => TOKEN.test(getText(el));

  // Enter-to-send (capture phase, before the page handler).
  document.addEventListener('keydown', (e) => {
    if (bypass) return;
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      const el = editable(); if (!el || getText(el).trim() === '') return;
      if (alreadyMasked(el)) return;   // let the masked text send natively; no re-intercept
      e.preventDefault(); e.stopImmediatePropagation();
      intercept((node) => {
        node.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
      });
    }
  }, true);

  // Click-to-send: the composer also submits via the send button, not only Enter. Hook it too, or the
  // button path forwards the ORIGINAL text unmasked (fail-OPEN). aria-label*="send" covers ChatGPT
  // "Send prompt", Claude "Send message", Gemini "Send"; data-testid/id cover ChatGPT's icon button.
  const SEND_SEL = '[data-testid="send-button"],#composer-submit-button,'
    + 'button[aria-label*="send" i],button.send-button,.send-button button,button[data-testid="composer-send-button"]';
  document.addEventListener('click', (e) => {
    if (bypass) return;
    const btn = e.target.closest ? e.target.closest(SEND_SEL) : null;
    if (!btn) return;
    const el = editable(); if (!el || getText(el).trim() === '') return;
    if (alreadyMasked(el)) return;   // already masked by another instance; let the click submit natively
    e.preventDefault(); e.stopImmediatePropagation();
    intercept(() => btn.click());   // refire wrapped in bypass by intercept; re-entrant click is ignored
  }, true);
  // ponytail: handles click-submit. A provider that submits on pointerdown/mousedown would need that
  // event added here the same way.

  // ---- inbound un-scrub: restore tokens in the visible conversation ----
  let timer = null;
  const pending = new WeakSet();   // text nodes already queued, so we don't loop on our own edits

  function textNodesWithTokens(root) {
    const out = [];
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = w.nextNode())) {
      if (!pending.has(node) && TOKEN.test(node.nodeValue)) out.push(node);
    }
    return out;
  }

  async function restoreNode(node) {
    try {
      for (let i = caseIds.length - 1; i >= 0 && i >= caseIds.length - 8; i--) {
        const r = await ask({ type: 'restore', caseId: caseIds[i], text: node.nodeValue });
        if (r && r.ok && r.text !== node.nodeValue) { node.nodeValue = r.text; }
        if (!TOKEN.test(node.nodeValue)) break;   // all tokens resolved
      }
    } finally {
      // Always release the in-flight guard. A streamed reply mutates the node WHILE this restore is
      // awaiting, so the node can finish still holding a token; if we only released on "unchanged" it
      // would stay in `pending` forever and every later sweep would skip it (tokens stuck on screen).
      // Releasing here lets the next sweep re-check it; a fully-restored node has no token left, so it
      // simply isn't re-selected — no loop.
      pending.delete(node);
    }
  }

  function sweep() {
    const nodes = textNodesWithTokens(document.body);
    for (const n of nodes) { pending.add(n); restoreNode(n); }
  }

  new MutationObserver(() => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(sweep, 400);   // debounce: wait for streaming to settle
  }).observe(document.body, { childList: true, subtree: true, characterData: true });
})();
