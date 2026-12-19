import { sanitize, restoreText, Blocked } from './detector.js';

let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; console.error('FAIL:', m); } };

// MUST_MASK: each isolates one recognizer; expect >=1 masked item, no leak, clean round-trip.
const MUST_MASK = [
  ['bare claim',    'the claim MMIC-2025-0456 today.',        'MMIC-2025-0456'],
  ['bare policy',   'the policy HO-88213 today.',             'HO-88213'],
  ['bare mortgage', 'the loan LN-55012 today.',               'LN-55012'],
  ['street',        'mail to 4821 Clearwater Avenue today.',  '4821 Clearwater Avenue'],
  ['city,state',    'near Marietta, GA today.',               'Marietta, GA'],
  ['city state zip','near Cape Verdant FL 33140 today.',      '33140'],
  ['dob',           'dob 04/12/1979 noted.',                  '04/12/1979'],
  ['vin',           'vin 1HGCM82633A004352 logged.',          '1HGCM82633A004352'],
  ['ein',           'ein 12-3456789 today.',                  '12-3456789'],
  ['ipv4',          'host 192.168.14.22 today.',              '192.168.14.22'],
  ['zip+4',         'zone 30301-1452 today.',                 '30301-1452'],
  ['npn',           'npn 18763522 on the plan.',              '18763522'],
  ['member id',     'member id MBR-99812 on the plan.',       'MBR-99812'],
  ['agent license', 'agent license LIC-7741234 on record.',   'LIC-7741234'],
];
for (const [name, text, leak] of MUST_MASK) {
  try {
    const { candidate, counts, mapping } = sanitize(text, []);
    const n = Object.values(counts).reduce((a, b) => a + b, 0);
    ok(n >= 1, `MUST_MASK ${name}: nothing masked`);
    ok(!candidate.includes(leak), `MUST_MASK ${name}: real value "${leak}" leaked`);
    ok(restoreText(candidate, mapping) === text, `MUST_MASK ${name}: restore round-trip`);
  } catch (e) { fail++; console.error(`FAIL: MUST_MASK ${name} threw`, e.reasons || e.message); }
}

// MUST_KEEP: controls that must stay verbatim (no masking).
const MUST_KEEP = [
  'policy limit was raised.',
  'Date of loss noted.',
  'claim was denied.',
  'Go OR stay.',
  'Replacement cost value applies.',
  'certificate of occupancy filed.',
  'version 2.5.1 shipped.',
  'licensed and bonded crew.',
];
for (const text of MUST_KEEP) {
  try {
    const { candidate, counts } = sanitize(text, []);
    const n = Object.values(counts).reduce((a, b) => a + b, 0);
    ok(n === 0 && candidate === text, `MUST_KEEP masked a control: "${text}" -> "${candidate}"`);
  } catch (e) { fail++; console.error(`FAIL: MUST_KEEP "${text}" threw`, e.reasons || e.message); }
}

// Declared-identity masking + restore.
{
  const text = 'Help with the file for Jennifer Lewis regarding the roof.';
  const { candidate, mapping } = sanitize(text, [['PERSON', 'Jennifer Lewis']]);
  ok(!candidate.includes('Jennifer'), 'declared identity leaked the name');
  ok(/\[\[ALLY_/.test(candidate), 'declared identity produced no token');
  ok(restoreText(candidate, mapping) === text, 'declared identity restore failed');
}

// Block-class fail-closed: prohibited content must throw, never mask-through.
for (const [name, text, reason] of [
  ['ssn', 'my ssn is 123-45-6789 ok', 'SSN'],
  ['privilege', 'this is attorney-client privileged material', 'RESTRICTED'],
]) {
  let threw = null;
  try { sanitize(text, []); } catch (e) { threw = e; }
  ok(threw instanceof Blocked && threw.reasons.includes(reason), `block ${name}: expected Blocked(${reason})`);
}

// Dedup: a repeated value reuses one token.
{
  const { candidate } = sanitize('claim MMIC-2025-0456 and again claim MMIC-2025-0456 end.', []);
  const toks = candidate.match(/\[\[ALLY_[A-Z]+_[0-9a-f]+\]\]/g) || [];
  ok(toks.length === 2 && toks[0] === toks[1], 'dedup: repeated value should reuse one token');
}

console.log(`detector.test.mjs: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
