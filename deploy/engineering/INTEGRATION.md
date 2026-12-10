# Engineering edition — mediated boundary integration

**SYNTHETIC DATA ONLY.** For internal tools/agents that must mask PII/PPI before any model call.
The local boundary is the single mediated surface; there is no bypass.

## Model

Your tool never sends user text to a provider directly. It sends to the local boundary
(`http://127.0.0.1:8765`, loopback-only, JSON-only), which masks, requires a review
acknowledgement, and returns the masked payload with `network_request: false`. Your tool then
submits that masked payload to the provider and, on reply, calls `restore` locally to re-insert
authorized placeholders. The gate is fail-closed: no `reviewed` ack → 403; single-use sealed
review; stale policy version → 409; expired → 404; tamper → 503; over-capacity → 429.

## Flow (see `docs/API.md` for the full contract)

1. `POST /api/v1/cases` `{synthetic_only:true}` → case id (anonymous, owner-scoped, short-lived).
2. `POST /api/v1/cases/{id}/prepare` `{synthetic_only:true, text, identifiers:[{kind,value}], provider}`
   → `{candidate, review_id, counts, state:"review_required"}`. Pass your claim's known parties in
   `identifiers` for exact declared-identity masking (the primary production path).
3. Review `candidate` against the source (human or your reviewer).
4. `POST /api/v1/cases/{id}/reviews/{review_id}/simulate` `{synthetic_only:true, reviewed:true}`
   → `{outbound_payload, network_request:false}`. This is the only payload-emitting call; it
   contacts no provider in this build (owner production gate).
5. Submit `outbound_payload` to the provider from your tool. On reply:
   `POST /api/v1/cases/{id}/restore` `{synthetic_only:true, text}` → `{restored}` (local only;
   rejects foreign/malformed placeholders with 422).

## Auth & boundary

- Bearer token per principal (`shield.__main__ add-user`, displayed once). Loopback Host/Origin only
  (else 403). JSON only (uploads 415, gzip 415, duplicate key 400, oversize 413, NaN 400).
- No `/v1/chat/completions` passthrough, no `/docs`. CSP `default-src 'none'`, `cache-control: no-store`.

## Limits (honest)

- Blind (undeclared) detection has known gaps on adversarial ASCII obfuscation; the declared-identity
  path masks exactly. Contextual ONNX NER is pending (HuggingFace egress blocked — owner packet item).
- Synthetic-only. No real credentials, records, or live transport until the owner production gate.
