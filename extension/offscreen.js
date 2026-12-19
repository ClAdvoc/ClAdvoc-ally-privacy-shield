// Offscreen OCR host. Runs in the extension origin, so a direct chrome-extension:// Worker is
// same-origin (workerBlobURL:false) and wasm runs under the extension CSP (wasm-unsafe-eval).
// Receives 'ocr_run' {png: ArrayBuffer} from background, returns {ok, words:[{text,bbox}]}.
// Returns ONLY word geometry + the OCR text tesseract read — no site data, no mapping.
'use strict';

let workerPromise = null;
function getWorker() {
  if (workerPromise) return workerPromise;
  workerPromise = Tesseract.createWorker('eng', 1, {
    workerPath: chrome.runtime.getURL('vendor/tess-worker.min.js'),
    corePath: chrome.runtime.getURL('vendor/core'),
    langPath: chrome.runtime.getURL('vendor/lang'),
    workerBlobURL: false,
  });
  return workerPromise;
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (!msg || msg.type !== 'ocr_run') return;        // ignore everything not addressed to OCR
  (async () => {
    try {
      const img = await new Promise((res, rej) => {
        const im = new Image(); im.onload = () => res(im); im.onerror = () => rej(new Error('decode failed')); im.src = msg.dataUrl;
      });
      const canvas = document.createElement('canvas');
      canvas.width = img.naturalWidth; canvas.height = img.naturalHeight;
      canvas.getContext('2d').drawImage(img, 0, 0);
      const worker = await getWorker();
      const { data } = await worker.recognize(canvas);  // canvas input is what tesseract reads reliably
      const words = (data.words || []).map((w) => ({ text: w.text, bbox: w.bbox }));
      reply({ ok: true, words });
    } catch (e) {
      reply({ ok: false, error: String((e && e.message) || e) });
    }
  })();
  return true;                                       // async reply
});
