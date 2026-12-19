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

  // ===================== Upload masking (file attachments) =====================
  // The composer path above masks TYPED text. This masks FILES the user attaches, before they upload,
  // then re-injects a masked version so the upload still goes through (John's people must be able to
  // upload documents, not just paste). Fail-closed: a file we can't inspect is DROPPED (never sent),
  // and image/scanned-doc masking is gated behind a human CONFIRM because OCR is best-effort — a missed
  // name on a scan would otherwise leak silently. Engines (pdf.js text + raster, tesseract.js OCR) are
  // bundled in /vendor — $0, fully local, no network.
  //
  // CSP note: a page-origin `new Worker(chrome-extension://…)` is blocked cross-origin, and a blob
  // worker would run under the SITE's CSP (which may forbid wasm). So OCR (wasm) runs in the extension's
  // OFFSCREEN document (our own CSP, wasm-unsafe-eval) via the background worker — the page never hosts
  // the OCR worker. pdf.js stays in-page but gets a same-origin blob worker (no wasm for text/raster).
  let fileBypass = false;          // true only while we re-dispatch our own masked file selection
  let pdfReady = null;             // promise: pdf.js worker wired to a same-origin blob

  const TEXT_RX = /\.(txt|csv|tsv|md|markdown|log|json|xml|html?|rtf)$/i;
  const IMG_RX = /\.(png|jpe?g|webp|gif|bmp|tiff?)$/i;
  const isTextFile = (f) => (f.type && (f.type.startsWith('text/') || f.type === 'application/json')) || TEXT_RX.test(f.name || '');
  const isPdfFile = (f) => f.type === 'application/pdf' || /\.pdf$/i.test(f.name || '');
  const isImageFile = (f) => (f.type && f.type.startsWith('image/')) || IMG_RX.test(f.name || '');
  const OFFICE_RX = /\.(docx|xlsx|pptx|docm|xlsm|pptm)$/i;
  const isOfficeFile = (f) => OFFICE_RX.test(f.name || '');
  const isZipFile = (f) => /\.zip$/i.test(f.name || '') || f.type === 'application/zip' || f.type === 'application/x-zip-compressed';
  const totalCount = (counts) => Object.values(counts || {}).reduce((a, b) => a + b, 0);
  const fileInput = () => document.querySelector('input[type="file"]');

  // pdf.js worker: a direct chrome-extension:// Worker is blocked cross-origin from the page, so fetch
  // the bundled worker (it's web-accessible) and point pdf.js at a same-origin blob: URL instead.
  function initPdf() {
    if (pdfReady) return pdfReady;
    pdfReady = (async () => {
      const resp = await fetch(chrome.runtime.getURL('vendor/pdf.worker.min.js'));
      const blobUrl = URL.createObjectURL(await resp.blob());
      pdfjsLib.GlobalWorkerOptions.workerSrc = blobUrl;
    })();
    return pdfReady;
  }

  async function maskFilename(name) {
    const dot = name.lastIndexOf('.');
    const base = dot > 0 ? name.slice(0, dot) : name;
    const ext = dot > 0 ? name.slice(dot) : '';
    const r = await ask({ type: 'mask', text: base });
    const safe = (r && r.allow) ? r.payload : 'document';   // a block-class filename -> neutral stub
    // Tokens in a filename are ugly and can confuse the uploader; collapse any to a tag.
    const clean = safe.replace(TOKEN, 'REDACTED').replace(/[\\/:*?"<>|]+/g, '_').replace(/\s+/g, ' ').trim();
    return (clean || 'document') + ext;
  }

  const canvasToBlob = (c, type) => new Promise((res) => c.toBlob(res, type || 'image/png', 0.92));

  // OCR runs in the extension's offscreen document (CSP-proof). Send the canvas as PNG bytes; get back
  // word boxes in the SAME pixel space, so we can black them out on the original canvas here.
  async function ocrWords(canvas) {
    // data URL (string) survives the content->background->offscreen message hops reliably; raw
    // ArrayBuffers do not clone dependably across runtime.sendMessage.
    const dataUrl = canvas.toDataURL('image/png');
    const r = await ask({ type: 'ocr', dataUrl });
    if (!r || !r.ok) return null;
    return r.words || [];                            // null => OCR unavailable (treat as unverifiable)
  }

  async function fileToCanvas(f) {
    const url = URL.createObjectURL(f);
    try {
      const img = await new Promise((res, rej) => {
        const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = url;
      });
      const c = document.createElement('canvas');
      c.width = img.naturalWidth || img.width; c.height = img.naturalHeight || img.height;
      c.getContext('2d').drawImage(img, 0, 0);
      return c;
    } finally { URL.revokeObjectURL(url); }
  }

  // OCR a canvas, ask the worker WHERE the PII is, black out the matching word boxes ON the canvas.
  // Returns the number of boxes redacted, or -1 if the worker could not classify (=> unverifiable).
  async function redactCanvas(canvas) {
    const words = await ocrWords(canvas);
    if (!words) return -1;                 // OCR unavailable -> caller treats file as unverifiable
    // Build a text whose char offsets line up EXACTLY with how we iterate words (word + single space),
    // so the worker's returned spans map back to word boxes deterministically.
    const ranges = []; const parts = []; let pos = 0;
    for (const word of words) {
      const t = word.text || '';
      ranges.push({ start: pos, end: pos + t.length, bbox: word.bbox });
      parts.push(t); pos += t.length + 1;
    }
    const joined = parts.join(' ');
    const r = await ask({ type: 'pii_spans', text: joined });
    if (!r || !r.ok) return -1;
    const spans = r.spans || [];
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#000';
    let n = 0;
    for (const rg of ranges) {
      if (!rg.bbox) continue;
      const hit = spans.some((s) => s.start < rg.end && s.end > rg.start);
      if (hit) { ctx.fillRect(rg.bbox.x0, rg.bbox.y0, rg.bbox.x1 - rg.bbox.x0, rg.bbox.y1 - rg.bbox.y0); n++; }
    }
    return n;
  }

  async function pdfInfo(file) {
    await initPdf();
    const buf = await file.arrayBuffer();
    const pdf = await pdfjsLib.getDocument({ data: buf }).promise;
    const pages = []; let allText = ''; let anyScanned = false;
    for (let p = 1; p <= pdf.numPages; p++) {
      const page = await pdf.getPage(p);
      const tc = await page.getTextContent();
      const t = tc.items.map((i) => i.str).join(' ').trim();
      allText += t + '\n';
      if (t.length < 20) anyScanned = true;   // little/no text layer on a page -> treat the PDF as scanned
      pages.push(page);
    }
    return { pages, allText: allText.trim(), anyScanned };
  }

  async function renderPage(page) {
    const vp = page.getViewport({ scale: 2 });
    const c = document.createElement('canvas'); c.width = vp.width; c.height = vp.height;
    await page.render({ canvasContext: c.getContext('2d'), viewport: vp }).promise;
    return c;
  }

  const td = new TextDecoder();
  const decodeEntities = (s) => s.replace(/&(amp|lt|gt|quot|apos|#39|#x27);/g, (_, e) =>
    ({ amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", '#39': "'", '#x27': "'" }[e] || _));

  // Pull human-visible text from an already-unzipped OOXML file. Run text: <w:t> (Word), <a:t>
  // (PowerPoint), <t> (Excel sharedStrings / inline). Author/title fields: docProps/core.xml. We
  // concatenate ALL of it and mask as ONE blob, so a name split across runs is still caught.
  function extractOfficeText(files) {
    const RUN = /<(?:w:t|a:t|t)(?:\s[^>]*)?>([^<]*)<\/(?:w:t|a:t|t)>/g;
    const META = /<(?:dc:creator|dc:title|dc:subject|cp:lastModifiedBy|dc:description)(?:\s[^>]*)?>([^<]*)<\//g;
    const out = [];
    for (const path in files) {
      if (!/\.xml$/i.test(path) || !/^(word\/|ppt\/|xl\/|docProps\/)/i.test(path)) continue;
      const xml = td.decode(files[path]);
      let m;
      while ((m = RUN.exec(xml))) out.push(decodeEntities(m[1]));
      if (/docProps\//i.test(path)) while ((m = META.exec(xml))) out.push(decodeEntities(m[1]));
    }
    return out.join(' ').replace(/\s+/g, ' ').trim();
  }

  // Office (docx/xlsx/pptx) = a zip of XML + media. Mask the text to a .txt AND OCR-redact every
  // embedded image (they carry PII too). Fail closed if the zip won't open or an image won't verify.
  async function processOffice(f) {
    let files;
    try { files = fflate.unzipSync(new Uint8Array(await f.arrayBuffer())); }
    catch (e) { return { name: f.name, status: 'blocked', note: 'Office file unreadable — not sent', count: 0 }; }
    const maskedName = await maskFilename(f.name || 'document');
    const r = await ask({ type: 'mask', text: extractOfficeText(files) });
    if (!r.allow) return { name: f.name, status: 'blocked', note: 'blocked (' + r.reason + ')', count: 0 };
    let count = totalCount(r.counts);
    if (count > 0 && r.caseId) caseIds.push(r.caseId);
    const masked = [new File([r.payload], maskedName.replace(/\.[^.]*$/, '') + '.txt', { type: 'text/plain' })];
    const canvases = []; let imgIdx = 0;
    for (const p in files) {
      if (!/\/media\//i.test(p) || !IMG_RX.test(p) || !files[p].length) continue;
      const c = await fileToCanvas(new File([files[p]], p.split('/').pop(), {}));
      const n = await redactCanvas(c);
      if (n < 0) return { name: f.name, status: 'blocked', note: 'OCR could not verify an embedded image — not sent', count: 0 };
      masked.push(new File([await canvasToBlob(c, 'image/png')], maskedName.replace(/\.[^.]*$/, '') + '-img' + (++imgIdx) + '.png', { type: 'image/png' }));
      canvases.push(c); count += n;
    }
    return { name: f.name, status: canvases.length ? 'ocr' : 'ready', kind: 'office', count, maskedFiles: masked, canvases,
      note: 'Office → masked text' + (imgIdx ? ' + ' + imgIdx + ' redacted image(s)' : '') + ' (layout dropped)' };
  }

  // Zip = recurse every entry back through processFile (text/pdf/image/office/nested-zip). Depth- and
  // count-guarded against zip bombs. Entries that can't be verified are dropped; the rest still send.
  async function processZip(f, depth) {
    let files;
    try { files = fflate.unzipSync(new Uint8Array(await f.arrayBuffer())); }
    catch (e) { return { name: f.name, status: 'blocked', note: 'zip unreadable — not sent', count: 0 }; }
    const names = Object.keys(files).filter((p) => !p.endsWith('/') && files[p].length);
    if (names.length > 60) return { name: f.name, status: 'blocked', note: 'zip has too many files to verify safely — not sent', count: 0 };
    const masked = []; const canvases = []; let count = 0; let dropped = 0;
    for (const p of names) {
      const d = await processFile(new File([files[p]], p.split('/').pop(), {}), depth + 1);
      if (d.status === 'blocked') { dropped++; continue; }
      for (const mf of (d.maskedFiles || [])) masked.push(mf);
      for (const c of (d.canvases || [])) canvases.push(c);
      count += d.count || 0;
    }
    if (!masked.length) return { name: f.name, status: 'blocked', note: 'nothing in the zip could be masked — not sent', count: 0 };
    return { name: f.name, status: canvases.length ? 'ocr' : 'ready', kind: 'zip', count, maskedFiles: masked, canvases,
      note: masked.length + ' file(s) masked' + (dropped ? ' · ' + dropped + ' unsupported dropped' : '') };
  }

  // Inspect one file -> descriptor. status: 'ready' (reliably masked, will send), 'ocr' (best-effort,
  // needs confirm, will send redacted), 'blocked' (can't verify -> will NOT send).
  async function processFile(f, depth = 0) {
    const maskedName = await maskFilename(f.name || 'document');

    if (isTextFile(f)) {
      const text = await f.text();
      const r = await ask({ type: 'mask', text });
      if (!r.allow) return { name: f.name, status: 'blocked', note: 'blocked (' + r.reason + ')', count: 0 };
      const count = totalCount(r.counts);
      if (count > 0 && r.caseId) caseIds.push(r.caseId);
      const out = new File([r.payload], maskedName.replace(/\.[^.]*$/, '') + '.txt', { type: 'text/plain' });
      return { name: f.name, status: 'ready', kind: 'text', count, maskedFiles: [out], note: 'text masked' };
    }

    if (isPdfFile(f)) {
      const info = await pdfInfo(f);
      if (!info.anyScanned) {
        const r = await ask({ type: 'mask', text: info.allText });
        if (!r.allow) return { name: f.name, status: 'blocked', note: 'blocked (' + r.reason + ')', count: 0 };
        const count = totalCount(r.counts);
        if (count > 0 && r.caseId) caseIds.push(r.caseId);
        const out = new File([r.payload], maskedName.replace(/\.pdf$/i, '') + '.txt', { type: 'text/plain' });
        return { name: f.name, status: 'ready', kind: 'pdf-text', count, maskedFiles: [out], note: 'text PDF → masked text (layout dropped)' };
      }
      // scanned PDF: rasterize every page, OCR + redact each, send as redacted PNGs
      const outFiles = []; const canvases = []; let total = 0;
      for (let i = 0; i < info.pages.length; i++) {
        const c = await renderPage(info.pages[i]);
        const n = await redactCanvas(c);
        if (n < 0) return { name: f.name, status: 'blocked', note: 'OCR could not verify a page', count: 0 };
        const blob = await canvasToBlob(c, 'image/png');
        outFiles.push(new File([blob], maskedName.replace(/\.pdf$/i, '') + '-p' + (i + 1) + '.png', { type: 'image/png' }));
        canvases.push(c); total += n;
      }
      return { name: f.name, status: 'ocr', kind: 'pdf-scan', count: total, maskedFiles: outFiles, canvases, note: info.pages.length + ' scanned page(s) → redacted images' };
    }

    if (isImageFile(f)) {
      const canvas = await fileToCanvas(f);
      const n = await redactCanvas(canvas);
      if (n < 0) return { name: f.name, status: 'blocked', note: 'OCR could not verify', count: 0 };
      const blob = await canvasToBlob(canvas, f.type && f.type.startsWith('image/') ? f.type : 'image/png');
      const out = new File([blob], maskedName, { type: blob.type });
      return { name: f.name, status: 'ocr', kind: 'image', count: n, maskedFiles: [out], canvases: [canvas], note: 'image OCR → redacted' };
    }

    if (isOfficeFile(f)) return await processOffice(f);

    if (isZipFile(f)) {
      if (depth >= 2) return { name: f.name, status: 'blocked', note: 'zip nested too deep — not sent', count: 0 };
      return await processZip(f, depth);
    }

    // anything else we can't crack open safely in-page -> fail closed.
    return { name: f.name, status: 'blocked', note: 'type not supported — not sent', count: 0 };
  }

  // One confirm panel for the whole attach. Shows every file + what was found; image/scan files show
  // the redacted preview so the user verifies the blackout before anything sends. Resolves true=send.
  function confirmPanel(descs) {
    return new Promise((resolve) => {
      const anySend = descs.some((d) => d.status !== 'blocked');
      const anyOcr = descs.some((d) => d.status === 'ocr');
      const wrap = document.createElement('div');
      wrap.style.cssText = 'position:fixed;inset:0;z-index:2147483647;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center';
      const box = document.createElement('div');
      box.style.cssText = 'background:#fff;color:#111;max-width:720px;width:92%;max-height:86%;overflow:auto;padding:18px;border-radius:12px;font:14px system-ui;box-shadow:0 6px 24px rgba(0,0,0,.35)';
      const head = document.createElement('div');
      head.innerHTML = '<b>Ally Privacy Shield — review attachment' + (descs.length > 1 ? 's' : '') + '</b>'
        + '<div style="margin-top:4px;color:#444">Only the masked version below will be uploaded. The original never leaves this browser.</div>';
      box.append(head);
      if (anyOcr) {
        const warn = document.createElement('div');
        warn.style.cssText = 'margin-top:10px;padding:8px 10px;background:#fff4e5;border:1px solid #f0c27a;border-radius:6px;color:#7a4a00';
        warn.textContent = 'Scanned/image files are read by OCR (best-effort). Check the black boxes cover every name, number, and address before you send.';
        box.append(warn);
      }
      for (const d of descs) {
        const row = document.createElement('div');
        row.style.cssText = 'margin-top:12px;padding:10px;border:1px solid #e3e3e3;border-radius:8px';
        const badge = d.status === 'blocked' ? '<span style="color:#b00020;font-weight:600">WILL NOT SEND</span>'
          : d.status === 'ocr' ? '<span style="color:#7a4a00;font-weight:600">OCR — verify below</span>'
            : '<span style="color:#12462e;font-weight:600">masked</span>';
        const info = document.createElement('div');
        info.innerHTML = '<div style="word-break:break-all"><b>' + escapeHtml(d.name || 'file') + '</b> — ' + badge + '</div>'
          + '<div style="color:#555;margin-top:2px">' + escapeHtml(d.note || '') + (d.count > 0 ? ' · ' + d.count + ' item(s) hidden' : '') + '</div>';
        row.append(info);
        for (const c of (d.canvases || [])) {
          const prev = c.cloneNode(false); const pctx = prev.getContext('2d');
          const scale = Math.min(1, 320 / c.width); prev.width = c.width * scale; prev.height = c.height * scale;
          pctx.drawImage(c, 0, 0, prev.width, prev.height);
          prev.style.cssText = 'margin-top:8px;max-width:100%;border:1px solid #ccc;border-radius:4px';
          row.append(prev);
        }
        box.append(row);
      }
      const bar = document.createElement('div'); bar.style.cssText = 'margin-top:16px;text-align:right';
      const no = document.createElement('button'); no.textContent = 'Cancel'; no.style.cssText = 'padding:8px 14px';
      const yes = document.createElement('button');
      yes.textContent = anySend ? 'Upload masked' : 'Nothing to upload';
      yes.disabled = !anySend;
      yes.style.cssText = 'margin-left:8px;padding:8px 14px;background:#12462e;color:#fff;border:0;border-radius:6px;cursor:pointer' + (anySend ? '' : ';opacity:.5;cursor:not-allowed');
      bar.append(no, yes); box.append(bar); wrap.append(box); document.body.append(wrap);
      const done = (v) => { wrap.remove(); resolve(v); };
      no.onclick = () => done(false); yes.onclick = () => { if (anySend) done(true); };
    });
  }

  const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  async function reinject(input, files) {
    const dt = new DataTransfer();
    for (const f of files) dt.items.add(f);
    input.files = dt.files;
    fileBypass = true;
    input.dispatchEvent(new Event('change', { bubbles: true }));
    fileBypass = false;
  }

  async function handleAttach(files, input) {
    toast('inspecting ' + files.length + ' file' + (files.length === 1 ? '' : 's') + '…');
    const descs = [];
    for (const f of files) {
      try { descs.push(await processFile(f)); }
      catch (e) { descs.push({ name: f.name, status: 'blocked', note: 'inspect failed; not sent', count: 0 }); }
    }
    const ok = await confirmPanel(descs);
    if (!ok) { toast('attachment cancelled; nothing sent.', true); return; }
    const out = [];
    for (const d of descs) if (d.status !== 'blocked' && d.maskedFiles) out.push(...d.maskedFiles);
    if (!out.length) { toast('no file could be safely masked; nothing sent.', true); return; }
    await reinject(input, out);
    const dropped = descs.filter((d) => d.status === 'blocked').length;
    toast('uploaded ' + out.length + ' masked file' + (out.length === 1 ? '' : 's') + (dropped ? (', dropped ' + dropped + ' unverifiable') : '') + '.');
  }

  // Intercept the three ways a file reaches the composer: the file picker (input change), drag-drop,
  // and clipboard paste. Capture phase + stopImmediatePropagation so the page's own upload never runs
  // on the ORIGINAL file; we re-inject the masked version via reinject() under fileBypass.
  document.addEventListener('change', (e) => {
    if (fileBypass) return;
    const inp = e.target;
    if (!inp || inp.tagName !== 'INPUT' || inp.type !== 'file' || !inp.files || !inp.files.length) return;
    const files = [...inp.files];
    e.preventDefault(); e.stopImmediatePropagation();
    try { inp.value = ''; } catch (_) {}            // clear native selection until we re-inject masked
    handleAttach(files, inp);
  }, true);

  document.addEventListener('drop', (e) => {
    if (fileBypass) return;
    const dtf = e.dataTransfer && e.dataTransfer.files;
    if (!dtf || !dtf.length) return;
    const files = [...dtf];
    const inp = fileInput();
    e.preventDefault(); e.stopImmediatePropagation();
    if (!inp) { toast('could not find the upload field; attachment stopped.', true); return; }
    handleAttach(files, inp);
  }, true);

  document.addEventListener('paste', (e) => {
    if (fileBypass) return;
    const pf = e.clipboardData && e.clipboardData.files;
    if (!pf || !pf.length) return;
    const files = [...pf];
    const inp = fileInput();
    e.preventDefault(); e.stopImmediatePropagation();
    if (!inp) { toast('could not find the upload field; paste stopped.', true); return; }
    handleAttach(files, inp);
  }, true);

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
