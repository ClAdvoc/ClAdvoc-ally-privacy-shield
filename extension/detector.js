// Self-contained in-extension PII/PPI detector — a faithful JS port of the Python engine
// (shield/policy.py RulesDetector + shield/detect.py HeuristicNameDetector). Runs in the MV3
// service worker and under node (core/detector tests), so Option A needs NO local engine, NO
// port 8765, and NO access token: the masking that used to happen in the Python boundary now
// happens here, in the same fail-closed shape (ADR-001: there is no send-original path).
//
// PARITY NOTE: this is layers 1 + 2b only — the exact detector John's Mac engine actually runs,
// because the ONNX NER model (layer 2c) is gitignored and was never shipped to his machine. The
// NER layer is a separate, stated follow-up (a bundled WASM model), not part of this build.
//
// Pure/injectable: no chrome.* or DOM here. crypto.getRandomValues (SW + node 18+) mints tokens.

'use strict';

const VERSION = 'synthetic-policy-1-js';
const MAX_TEXT = 100000;
const KINDS = ['PERSON','ADDRESS','EMAIL','PHONE','CLAIM','POLICY','MORTGAGE','IDENTIFIER','CONFIDENTIAL'];
const TOKEN = new RegExp('\\[\\[ALLY_[A-Z]+_[0-9a-f]{' + 32 + '}\\]\\]', 'g');
const RESERVED = /\[\[\s*ALLY_/i;

// Invisible / format codepoints that are NFKC-stable and not in Cc/Cf/Cs (mirror of policy.INVISIBLE).
const INVISIBLE = new Set([0x034F,0x115F,0x1160,0x1680,0x17B4,0x17B5,0x2800,0x3164,0xFFA0]);
for (let c = 0x180B; c <= 0x180E; c++) INVISIBLE.add(c);
for (let c = 0xFE00; c <= 0xFE0F; c++) INVISIBLE.add(c);
for (let c = 0xE0100; c <= 0xE01EF; c++) INVISIBLE.add(c);

const _SEP = '[-.\\u2013\\u2014 ]';   // - . en-dash em-dash space
const _CSEP = '[-.\\u2013\\u2014/ ]';
const _AWSKEY = 'A' + 'KIA[A-Z0-9]{16}';
const _SECRET_KW = ['pass(?:word|phrase|wd)','pwd','api[_ -]?key','secret','access[_ -]?token',
  'client[_ -]?secret','private[_ -]?key','authorization','bearer','token'].join('|');

const BLOCKS = {
  SSN: new RegExp('(?:(?<!\\d)\\d{3}' + _SEP + '\\d{2}' + _SEP + '\\d{4}(?!\\d)|\\bSSN[ \\t]*[:#=]?[ \\t]*\\d{9}(?!\\d))', 'gi'),
  FINANCIAL: /\b(?:bank[ \t]+account|routing[ \t]+number|account(?:[ \t]+(?:number|no\.?|#))?|credit[ \t]+card|card[ \t]+number|IBAN)[ \t]*[:#=]?[ \t]*(?:no\.?|#)?[ \t]*[A-Z0-9][A-Z0-9 -]{3,35}/gi,
  ACCOUNT_TOKEN: /\bACCT[-_]?\d{6,}\b/gi,
  CARD_LIKE: new RegExp('(?<!\\d)(?:\\d' + _CSEP + '?){12,18}\\d(?!\\d)', 'g'),
  GOVERNMENT_ID: /\b(?:passport|driver[’']?s?[ \t]+licen[cs]e|government[ \t]+id|social[ \t]+security(?:[ \t]+number)?)[ \t:=#]{0,8}(?:[A-Za-z]{1,10}[ \t:=#]{1,8})?[A-Z0-9][A-Z0-9-]{3,30}/gi,
  SECRET: new RegExp(
    '(?:\\b(?:sk|rk|ghp|github_pat|xox[baprs])[-_][A-Z0-9_-]{8,}' +
    '|\\b' + _AWSKEY + '\\b' +
    '|-----BEGIN [A-Z ]*PRIVATE KEY-----' +
    '|(?:' + _SECRET_KW + ')["\\s]{0,3}[:=][ \\t]*\\S' +
    '|(?:pass(?:word|phrase)|pwd)[ \\t]+is[ \\t]+\\S)', 'gi'),
  RESTRICTED: /\b(?:attorney[\s-]+client[\s-]+privileg\w*|attorney[\s-]+work[\s-]+product|privileged[\s-]+and[\s-]+confidential|strictly[\s-]+confidential|do[\s-]+not[\s-]+distribute)\b/gi,
};
const REPLACES = {
  EMAIL: /\b[A-Z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Z0-9-]{1,63}(?:\.[A-Z0-9-]{1,63}){1,8}\b/gi,
  PHONE: /(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)/g,
  CLAIM: /\b(?:CLM|CLAIM)[-_]?[A-Z0-9]+(?:[-_][A-Z0-9]+)*\b/gi,
  POLICY: /\b(?:POL|POLICY)[-_]?[A-Z0-9]+(?:[-_][A-Z0-9]+)*\b/gi,
  MORTGAGE: /\b(?:MTG|MORTGAGE)[-_]?[A-Z0-9]+(?:[-_][A-Z0-9]+)*\b/gi,
  IDENTIFIER: /\bINV[-_]?\d{4,}\b/gi,
  ADDRESS: /\b\d{1,6}[ \t]+(?:[A-Z0-9][A-Z0-9.'-]*[ \t]+){1,6}(?:Avenue|Ave\.?|Street|St\.?|Road|Rd\.?|Drive|Dr\.?|Lane|Ln\.?|Court|Ct\.?|Boulevard|Blvd\.?|Way|Place|Pl\.?)\b/gi,
};
const LABELS = {
  CLAIM: /\bclaim\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{2,79})/gi,
  POLICY: /\bpolicy\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{2,79})/gi,
  MORTGAGE: /\b(?:mortgage|loan)\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{2,79})/gi,
  IDENTIFIER: /\b(?:date\s+of\s+birth|d\.?o\.?b\.?|birth\s*date|born(?:\s+on)?)\b[ \t:=#]*((?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4})|(?:\d{4}-\d{2}-\d{2}))/gi,
  PERSON: /\b(?:policyholder|insured|claimant|customer)(?:\s+name)?[ \t]*:[ \t]*([^\r\n;,.]{2,100})/gi,
  ADDRESS: /\b(?:property|mailing|loss|street)\s+address[ \t]*:[ \t]*([^\r\n;]{3,200})/gi,
};
const _STATE = '(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)';
const CITYSTATE = new RegExp(
  '\\b[A-Z][a-z]+(?:[ \\t][A-Z][a-z]+){0,2}' +
  '(?:' +
  ',[ \\t]+' + _STATE + '\\b(?:[ \\t]+\\d{5}(?:-\\d{4})?)?' +
  '|[ \\t]+' + _STATE + '\\b[ \\t]+\\d{5}(?:-\\d{4})?' +
  '|[ \\t]+' + _STATE + '\\b(?=[.,;:)\\]]|$|\\n)' +
  ')', 'g');
const EXTRA_REPLACE = [
  ['IDENTIFIER', /\b[A-HJ-NPR-Z0-9]{17}\b/g],
  ['IDENTIFIER', /\b\d{2}-\d{7}\b/g],
  ['IDENTIFIER', /\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b/g],
  ['ADDRESS',    /\b\d{5}-\d{4}\b/g],
];
const EXTRA_LABEL = [
  ['IDENTIFIER', /\b(?:npn|npi|producer(?:\s+license)?|agent\s+license|license|lic|certificate|cert|member(?:\s+id)?|subscriber|group|parcel|apn|ein|tin|fein|tax\s*id)\b[ \t]*(?:number|no\.?|#|id)?[ \t]*[:#=]?[ \t]*([A-Z0-9][A-Z0-9/_-]{3,79})/gi],
];

const _ANCHOR = /\b(?:insured|named\s+insured|policyholder|claimant|adjuster|contractor|mortgagee|tenant|witness|attorney|spouse|customer|contact|attn|re|mr|mrs|ms|dr)\b[\s:.,-]*/gi;
const _TITLE_RUN_SRC = '\\b[A-Z][a-z]{1,}(?:[ \\t]+[A-Z][a-z]+){1,2}\\b';
const _TITLE_RUN = new RegExp(_TITLE_RUN_SRC, 'g');
const _TITLE_STICKY = new RegExp(_TITLE_RUN_SRC, 'y');
const _ORG = /\b[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z&.]+){0,3}\s*(?:\(fict\.\)|Mutual|Casualty|Insurance|Underwriters|P&C|LLC|Inc\.?|Group|Co\.?)\b/g;
const _STOP = new Set(['Coverage','Replacement','Policy','Claim','Wind','Hail','Date','Loss','Proof',
  'Mortgagee','Invoice','Contact','Street','Mailing','Property','Re','See','Section',
  'Carrier','Claimant','Insured','Deductible','Dear','The','This','Please','Attn']);
const _SPACED = /\b(?:[A-Za-z][ \t]){3,}[A-Za-z]\b/g;

function span(start, end, kind, block) { return { start, end, kind, block: !!block }; }

// Length-preserving accent/compat fold (mirror of policy._fold): one output char per input char.
function fold(s) {
  let out = '';
  for (const ch of s) { const n = ch.normalize('NFKD'); out += (n[0] || ch); }
  return out;
}

function allMatches(re, text) {
  re.lastIndex = 0;
  const out = [];
  let m;
  while ((m = re.exec(text)) !== null) {
    out.push(m);
    if (m.index === re.lastIndex) re.lastIndex++;
  }
  return out;
}

function hasDigit(s) { return /\d/.test(s); }

function labelSpan(m, kind) {
  const val = m[1];
  const s0 = m.index + m[0].lastIndexOf(val);
  const trimmed = val.replace(/\s+$/, '');
  const end = s0 + trimmed.length;
  return end > s0 ? span(s0, end, kind) : null;
}

function rulesScan(text, known) {
  const spans = [];
  for (const [kind, re] of Object.entries(BLOCKS))
    for (const m of allMatches(re, text)) spans.push(span(m.index, m.index + m[0].length, kind, true));
  for (const [kind, re] of Object.entries(REPLACES))
    for (const m of allMatches(re, text))
      if (!['CLAIM','POLICY','MORTGAGE'].includes(kind) || hasDigit(m[0]))
        spans.push(span(m.index, m.index + m[0].length, kind));
  for (const [kind, re] of Object.entries(LABELS))
    for (const m of allMatches(re, text)) {
      if (['CLAIM','POLICY','MORTGAGE'].includes(kind) && !hasDigit(m[1])) continue;
      const s = labelSpan(m, kind); if (s) spans.push(s);
    }
  for (const m of allMatches(CITYSTATE, text)) spans.push(span(m.index, m.index + m[0].length, 'ADDRESS'));
  for (const [kind, re] of EXTRA_REPLACE)
    for (const m of allMatches(re, text)) spans.push(span(m.index, m.index + m[0].length, kind));
  for (const [kind, re] of EXTRA_LABEL)
    for (const m of allMatches(re, text)) {
      if (!hasDigit(m[1])) continue;
      const s = labelSpan(m, kind); if (s) spans.push(s);
    }
  const folded = fold(text);
  for (const [kind, value] of known) {
    const toks = value.trim().split(/[\s\-_]+/).filter(Boolean);
    if (!toks.length) continue;
    const pat = toks.map((t) => fold(t).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[\\s\\-_]+');
    for (const m of allMatches(new RegExp(pat, 'gi'), folded))
      spans.push(span(m.index, m.index + m[0].length, kind));
  }
  return spans;
}

function heuristicScan(text) {
  const spans = [];
  for (const m of allMatches(_SPACED, text)) spans.push(span(m.index, m.index + m[0].length, 'PERSON'));
  for (const a of allMatches(_ANCHOR, text)) {
    const at = a.index + a[0].length;
    _TITLE_STICKY.lastIndex = at;
    const m = _TITLE_STICKY.exec(text);
    if (m && m.index === at && !_STOP.has(m[0].split(/\s+/)[0]))
      spans.push(span(m.index, m.index + m[0].length, 'PERSON'));
  }
  for (const m of allMatches(_TITLE_RUN, text)) {
    const first = m[0].split(/\s+/)[0];
    if (_STOP.has(first)) continue;
    const before = text.slice(0, m.index).replace(/\s+$/, '');
    if (!before || '.!?:'.includes(before[before.length - 1])) continue;
    spans.push(span(m.index, m.index + m[0].length, 'PERSON'));
  }
  for (const m of allMatches(_ORG, text))
    if (!_STOP.has(m[0].split(/\s+/)[0])) spans.push(span(m.index, m.index + m[0].length, 'IDENTIFIER'));
  return spans;
}

function scan(text, known) { return rulesScan(text, known).concat(heuristicScan(text)); }

class Blocked extends Error {
  constructor(reasons) { super('BLOCKED'); this.reasons = [...new Set(reasons)].sort(); }
}

function validateText(text, tokensOk) {
  if (!text.trim() || text.length > MAX_TEXT) throw new Blocked(['EMPTY_OR_OVERSIZE']);
  if (text.includes('\uFFFD')) throw new Blocked(['DECODING_REPLACEMENT_CHAR']);
  if (text.normalize('NFKC') !== text) throw new Blocked(['UNSUPPORTED_ENCODING_OR_CONTROL']);
  for (const ch of text) {
    if (ch === '\n' || ch === '\r' || ch === '\t') continue;
    if (/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(ch)) throw new Blocked(['UNSUPPORTED_ENCODING_OR_CONTROL']);
    if (/\p{Zs}/u.test(ch) && ch !== ' ') throw new Blocked(['UNSUPPORTED_ENCODING_OR_CONTROL']);
    if (INVISIBLE.has(ch.codePointAt(0))) throw new Blocked(['UNSUPPORTED_ENCODING_OR_CONTROL']);
  }
  if (!tokensOk && RESERVED.test(text)) throw new Blocked(['RESERVED_PLACEHOLDER']);
}

function merge(spans, length) {
  const out = [];
  const sorted = spans.slice().sort((a, b) =>
    a.start - b.start || b.end - a.end || (a.kind < b.kind ? -1 : a.kind > b.kind ? 1 : 0));
  for (const s of sorted) {
    if (!(s.start >= 0 && s.start < s.end && s.end <= length) || (!s.block && !KINDS.includes(s.kind)))
      throw new Error('Invalid detector span');
    if (out.length && s.start < out[out.length - 1].end) {
      const p = out.pop();
      const kind = p.kind === s.kind ? p.kind : 'IDENTIFIER';
      out.push(span(p.start, Math.max(p.end, s.end), kind, p.block || s.block));
    } else out.push(s);
  }
  return out;
}

function hex32() {
  const b = new Uint8Array(16);
  (globalThis.crypto || require('crypto').webcrypto).getRandomValues(b);
  return [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
}

function sanitize(text, known = []) {
  validateText(text, false);
  for (const [kind, value] of known) {
    if (!KINDS.includes(kind) || !(value.length >= 2 && value.length <= 200))
      throw new Blocked(['INVALID_DECLARED_IDENTIFIER']);
    validateText(value, false);
  }
  const findings = scan(text, known);
  const blocks = findings.filter((s) => s.block).map((s) => s.kind);
  if (blocks.length) throw new Blocked(blocks);
  const spans = merge(findings, text.length);
  const parts = [];
  let cursor = 0;
  const counts = {};
  const mapping = {};
  const seen = new Map();
  for (const s of spans) {
    if (s.end - s.start > 200) throw new Blocked(['IDENTIFIER_SPAN_TOO_LARGE']);
    const original = text.slice(s.start, s.end);
    const mkey = s.kind + '|' + original;
    let tok = seen.get(mkey);
    if (!tok) { tok = '[[ALLY_' + s.kind + '_' + hex32() + ']]'; seen.set(mkey, tok); mapping[tok] = original; }
    parts.push(text.slice(cursor, s.start), tok);
    cursor = s.end;
    counts[s.kind] = (counts[s.kind] || 0) + 1;
  }
  parts.push(text.slice(cursor));
  const candidate = parts.join('');
  if (candidate.length > MAX_TEXT) throw new Blocked(['CANDIDATE_TOO_LARGE']);
  const residual = candidate.replace(TOKEN, '\n');
  if (scan(residual, known).length) throw new Blocked(['RESIDUAL_DETECTION']);
  return { candidate, counts, mapping };
}

function restoreText(text, mapping) {
  return text.replace(TOKEN, (t) => (Object.prototype.hasOwnProperty.call(mapping, t) ? mapping[t] : t));
}

const api = { VERSION, KINDS, TOKEN, sanitize, restoreText, validateText, scan, merge, Blocked };
if (typeof module !== 'undefined' && module.exports) module.exports = api;
export { VERSION, KINDS, TOKEN, sanitize, restoreText, validateText, scan, merge, Blocked };
