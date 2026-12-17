// Fail-closed unit tests for the extension gate core. Run: node extension/core.test.mjs
// No framework (ponytail). Each case drives gate()/release() with a stub fetch and asserts that
// ONLY the happy path yields allow:true / a payload; every failure yields allow:false.
import assert from 'node:assert';
import { gate, release, autoMask, restore } from './core.js';

const BASE = 'http://127.0.0.1:8765', TOK = 'test-token';
const resp = (status, body) => Promise.resolve({ status, json: () => Promise.resolve(body) });

// Scripted fetch: maps a URL-substring to a queued response; unmatched → throw (network error).
function stub(routes) {
  return (url) => {
    for (const [frag, r] of routes) if (url.includes(frag)) return typeof r === 'function' ? r() : r;
    return Promise.reject(new Error('ECONNREFUSED'));
  };
}

async function main() {
  // Happy path: case → prepare(review_required) → release → masked payload.
  // order: specific suffixes before '/cases' (which every URL also contains)
  const ok = stub([
    ['/prepare', resp(200, { candidate: 'Insured [[ALLY_PERSON_x]] filed', review_id: 'r1', state: 'review_required', counts: { PERSON: 1 } })],
    ['/simulate', resp(200, { outbound_payload: 'Insured [[ALLY_PERSON_x]] filed', network_request: false })],
    ['/cases', resp(201, { id: 'c1' })],
  ]);
  const g = await gate(ok, { base: BASE, token: TOK, text: 'Insured Jane Doe filed' });
  assert.equal(g.allow, false); assert.equal(g.review, true); assert.equal(g.reviewId, 'r1');
  assert.ok(!g.candidate.includes('Jane Doe'), 'candidate must be masked');
  const rel = await release(ok, { base: BASE, token: TOK, caseId: g.caseId, reviewId: g.reviewId });
  assert.equal(rel.allow, true); assert.ok(rel.payload && !rel.payload.includes('Jane Doe'));

  // Server blocked prohibited content (422) → no send.
  const blk = await gate(stub([['/prepare', resp(422, { reasons: ['SSN'] })], ['/cases', resp(201, { id: 'c' })]]),
    { base: BASE, token: TOK, text: 'SSN 123-45-6789' });
  assert.equal(blk.allow, false); assert.equal(blk.reason, 'prohibited_content');

  // Boundary unreachable (network throw) at every step → no send.
  const down = await gate(() => Promise.reject(new Error('ECONNREFUSED')), { base: BASE, token: TOK, text: 'x' });
  assert.equal(down.allow, false); assert.equal(down.reason, 'boundary_unreachable');

  // Prepare returns an unexpected shape (missing review_id) → no send.
  const bad = await gate(stub([['/prepare', resp(200, { candidate: 'x', state: 'review_required' })], ['/cases', resp(201, { id: 'c' })]]),
    { base: BASE, token: TOK, text: 'x' });
  assert.equal(bad.allow, false); assert.equal(bad.reason, 'unexpected_prepare');

  // Replay / stale review at release (409) → no send.
  const replay = await release(stub([['/simulate', resp(409, {})]]), { base: BASE, token: TOK, caseId: 'c', reviewId: 'r' });
  assert.equal(replay.allow, false); assert.equal(replay.reason, 'simulate_failed_409');

  // Release network error → no send.
  const relDown = await release(() => Promise.reject(new Error('x')), { base: BASE, token: TOK, caseId: 'c', reviewId: 'r' });
  assert.equal(relDown.allow, false); assert.equal(relDown.reason, 'boundary_unreachable');

  // Simulate returns 200 but no payload → no send.
  const noPay = await release(stub([['/simulate', resp(200, { network_request: false })]]), { base: BASE, token: TOK, caseId: 'c', reviewId: 'r' });
  assert.equal(noPay.allow, false); assert.equal(noPay.reason, 'no_payload');

  // --- autoMask (silent): prepare + release in one; still fail-closed ---
  const autoOk = stub([
    ['/prepare', resp(200, { candidate: 'Insured [[ALLY_PERSON_x]] filed', review_id: 'r1', state: 'review_required', counts: { PERSON: 1 } })],
    ['/simulate', resp(200, { outbound_payload: 'Insured [[ALLY_PERSON_x]] filed', network_request: false })],
    ['/cases', resp(201, { id: 'c1' })],
  ]);
  const am = await autoMask(autoOk, { base: BASE, token: TOK, text: 'Insured Jane Doe filed' });
  assert.equal(am.allow, true, 'autoMask happy path allows');
  assert.ok(am.payload && !am.payload.includes('Jane Doe'), 'autoMask payload is masked');
  assert.equal(am.caseId, 'c1'); assert.deepEqual(am.counts, { PERSON: 1 });

  // autoMask where the server blocks at prepare → no send.
  const amBlk = await autoMask(stub([['/prepare', resp(422, {})], ['/cases', resp(201, { id: 'c' })]]),
    { base: BASE, token: TOK, text: 'SSN 123-45-6789' });
  assert.equal(amBlk.allow, false, 'autoMask fail-closed on 422');

  // autoMask where release yields no payload → no send (never forwards raw text).
  const amNoPay = await autoMask(stub([
    ['/prepare', resp(200, { candidate: 'x [[ALLY_PERSON_x]]', review_id: 'r', state: 'review_required', counts: {} })],
    ['/simulate', resp(200, { network_request: false })],
    ['/cases', resp(201, { id: 'c' })],
  ]), { base: BASE, token: TOK, text: 'x' });
  assert.equal(amNoPay.allow, false, 'autoMask fail-closed when release has no payload');

  // --- restore (inbound un-scrub) ---
  const rs = await restore(stub([['/restore', resp(200, { restored: 'Dear Jane Doe', local_only: true })]]),
    { base: BASE, token: TOK, caseId: 'c1', text: 'Dear [[ALLY_PERSON_x]]' });
  assert.equal(rs.ok, true); assert.equal(rs.text, 'Dear Jane Doe');

  // restore boundary down → not ok (caller leaves tokens in place, never invents values).
  const rsDown = await restore(() => Promise.reject(new Error('x')), { base: BASE, token: TOK, caseId: 'c', text: 't' });
  assert.equal(rsDown.ok, false); assert.equal(rsDown.reason, 'boundary_unreachable');

  console.log('OK: fail-closed gate core — happy path sends masked payload; all failure modes block; autoMask + restore verified');
}
main().catch((e) => { console.error('FAIL', e); process.exit(1); });
