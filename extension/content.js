// Content script: intercepts the composer send on supported provider pages so no raw text leaves
// the page. It blocks the native send, asks the background worker to mask+gate, shows the masked
// candidate for review, and only re-sends the server's masked payload after the user approves.
//
// Fail-closed: if the boundary is unreachable / not configured / blocks, the send is cancelled and
// the user is told — there is NO path that forwards the original text. Per-site send re-triggering
// is best-effort (DOM differs per provider); the no-raw-send guarantee does not depend on it.
(() => {
  'use strict';
  let bypass = false;   // set only while re-dispatching an already-masked, approved send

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

  function notify(text) {
    const d = document.createElement('div');
    d.style.cssText = 'position:fixed;bottom:16px;right:16px;z-index:2147483647;background:#b00020;color:#fff;padding:10px 14px;border-radius:8px;font:13px system-ui;max-width:360px';
    d.textContent = 'Ally Privacy Shield: ' + text;
    document.body.append(d); setTimeout(() => d.remove(), 6000);
  }

  async function intercept(refire) {
    const el = editable(); if (!el) return;
    const text = getText(el).trim(); if (!text) return;
    const g = await ask({ type: 'gate', text });
    if (g.review) {
      const approved = await modal(g.candidate, g.counts);
      if (!approved) { notify('send cancelled.'); return; }
      const r = await ask({ type: 'release', caseId: g.caseId, reviewId: g.reviewId });
      if (!r.allow) { notify('blocked (' + r.reason + '); nothing sent.'); return; }
      setText(el, r.payload);
      bypass = true; refire(el); bypass = false;      // re-send the MASKED payload only
    } else {
      notify('blocked (' + g.reason + '); nothing sent.');   // fail-closed: never send the original
    }
  }

  // Enter-to-send (capture phase, before the page handler).
  document.addEventListener('keydown', (e) => {
    if (bypass) return;
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      const el = editable(); if (!el || getText(el).trim() === '') return;
      e.preventDefault(); e.stopImmediatePropagation();
      intercept((node) => {
        node.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
      });
    }
  }, true);
})();
