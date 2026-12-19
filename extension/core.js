// Fail-closed gate client for the Ally Privacy Shield local boundary (Workforce in-page capture).
//
// Invariant: the ONLY string that may reach a provider is the server's masked `outbound_payload`,
// returned by `release()` after an explicit human review ack. Every other path — network error,
// timeout, non-200, server block (422), or an unexpected response shape — returns {allow:false}.
// There is no "send original" branch anywhere in this module, by design (ADR-001, no send-as-is).
//
// Pure/injectable: `fetchImpl` is passed in, so this runs in a Chrome service worker and under node
// (see core.test.mjs). No chrome.* or DOM here.

function blocked(reason) { return { allow: false, reason }; }

async function post(fetchImpl, base, token, path, body) {
  return fetchImpl(base + path, {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
    body: JSON.stringify({ synthetic_only: true, ...body }),
  });
}

// Step 1: open a case and prepare a masked candidate. Returns a review handle (allow:false until
// the human acks) or {allow:false, reason} on any failure. Never returns the raw text.
export async function gate(fetchImpl, { base, token, text, provider = 'ChatGPT', identifiers = [] }) {
  try {
    const caseRes = await post(fetchImpl, base, token, '/api/v1/cases', {});
    if (caseRes.status !== 201) return blocked('case_create_failed_' + caseRes.status);
    const caseId = (await caseRes.json()).id;
    const prep = await post(fetchImpl, base, token, `/api/v1/cases/${caseId}/prepare`,
      { text, identifiers, provider });
    if (prep.status === 422) return blocked('prohibited_content');      // server blocked — do not send
    if (prep.status !== 200) return blocked('prepare_failed_' + prep.status);
    const p = await prep.json();
    if (!p || typeof p.candidate !== 'string' || !p.review_id || p.state !== 'review_required') {
      return blocked('unexpected_prepare');
    }
    return { allow: false, review: true, caseId, reviewId: p.review_id, candidate: p.candidate, counts: p.counts || {} };
  } catch (_e) {
    return blocked('boundary_unreachable');   // fail closed: never fall through to a raw send
  }
}

// Step 2: after the human reviews `candidate` and acks, release the masked payload. The provider
// receives THIS string, never the original. Single-use server-side (replay → 409 → blocked here).
export async function release(fetchImpl, { base, token, caseId, reviewId }) {
  try {
    const res = await post(fetchImpl, base, token,
      `/api/v1/cases/${caseId}/reviews/${reviewId}/simulate`, { reviewed: true });
    if (res.status !== 200) return blocked('simulate_failed_' + res.status);
    const r = await res.json();
    if (typeof r.outbound_payload !== 'string' || !r.outbound_payload) return blocked('no_payload');
    return { allow: true, payload: r.outbound_payload };
  } catch (_e) {
    return blocked('boundary_unreachable');
  }
}

// SILENT auto-mask: prepare + immediately release in one call, no human step. Used in auto mode.
// Still fail-closed: any failure returns {allow:false} — the caller must never send the raw text.
// Returns {allow:true, payload, caseId, counts} on success; the masked `payload` is the ONLY string
// the caller may forward. `counts` lets the caller show a non-blocking "masked N items" toast.
export async function autoMask(fetchImpl, { base, token, text, provider = 'ChatGPT', identifiers = [] }) {
  const g = await gate(fetchImpl, { base, token, text, provider, identifiers });
  if (!g.review) return g;                                   // already {allow:false, reason}
  const r = await release(fetchImpl, { base, token, caseId: g.caseId, reviewId: g.reviewId });
  if (!r.allow) return r;
  return { allow: true, payload: r.payload, caseId: g.caseId, counts: g.counts };
}

// Inbound un-scrub: turn the provider's reply (which contains the opaque [[ALLY_…]] tokens) back into
// the real values, locally, for a given case. Resolution is server-side and local-only; tokens that
// don't belong to this case are left untouched. Returns {ok:true, text} or {ok:false, reason}.
export async function restore(fetchImpl, { base, token, caseId, text }) {
  try {
    const res = await post(fetchImpl, base, token, `/api/v1/cases/${caseId}/restore`, { text });
    if (res.status !== 200) return { ok: false, reason: 'restore_failed_' + res.status };
    const r = await res.json();
    if (typeof r.restored !== 'string') return { ok: false, reason: 'unexpected_restore' };
    return { ok: true, text: r.restored };
  } catch (_e) {
    return { ok: false, reason: 'boundary_unreachable' };
  }
}
