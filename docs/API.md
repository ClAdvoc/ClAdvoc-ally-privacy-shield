# Local API contract — v1

Base URL: `http://127.0.0.1:8765` (or the explicit CLI port). This is a synthetic-only local API, not an AI proxy. Do not expose it on a LAN or the internet. All `/api/v1/*` routes require `Authorization: Bearer <generated-local-token>`. No cloud credentials or paid APIs. JSON bodies only, strict schema, no unknown fields. `synthetic_only` must be true on every POST. Host and Origin checks, no CORS, no-store and CSP. All timestamps are integer Unix seconds. Case and review IDs are UUIDs; placeholders are opaque random scoped values.

| Method | Path | Request | Success | Purpose |
|---|---|---|---|---|
| GET | `/` | None | HTML | Local UI |
| GET | `/ui/app.js` | None | JS | UI logic |
| GET | `/ui/style.css` | None | CSS | UI styles |
| GET | `/api/v1/status` | None | 200 | Mode, policy and supported types |
| GET | `/api/v1/cases` | None | 200 | Own non-expired cases |
| POST | `/api/v1/cases` | `{"synthetic_only":true}` | 201 | Create a seven-day case |
| DELETE | `/api/v1/cases/{cid}` | None | 200 | Logical deletion and cascade |
| POST | `/api/v1/cases/{cid}/import-document` | ImportDocument | 200 | Restricted local document-to-text derivative |
| POST | `/api/v1/cases/{cid}/prepare` | PrepareRequest | 200 | Generate candidate for review |
| POST | `/api/v1/cases/{cid}/reviews/{rid}/simulate` | ReleaseRequest | 200 | Single-use local simulation |
| POST | `/api/v1/cases/{cid}/restore` | RestoreRequest | 200 | Restore authorized placeholders locally |
| GET | `/api/v1/events` | None | 200 | Latest 100 metadata-only events |

## Status

```json
{"mode":"synthetic_only","egress":"disabled","policy":"synthetic-policy-1","detector":"deterministic baseline","supported":["text/plain"],"local_import":["txt","docx","xlsx","pdf"],"import_semantics":"restricted text extraction; review against original; not a file redactor","providers":["ChatGPT","Claude","Gemini","Other AI"]}
```

## Cases

Create returns an object with `id`, `created_at`, `expires_at`. List returns an array of these objects. Delete returns `{"deleted":true}`. IDs must be scoped to the token's principal. Case names are deliberately not accepted, preventing claim numbers or names from being stored in case metadata. Expired cases cannot be used. CLI purges expired records; case creation prunes expired cases for that principal; prepare prunes expired reviews in the selected case. Up to 50 active cases per principal, 100 live reviews per case and 1000 mapping records per case. Reviews expire in 900 seconds or at case expiry, whichever is earlier. Event history is limited to 5000 records per principal. Purge scheduling and backup policies are production gates.

## ImportDocument (v0.2.0)

`{"synthetic_only":true,"kind":"txt","encoded":"<canonical base64 file bytes>"}`. `kind` is `txt`, `docx`, `xlsx`, or `pdf`. File bytes are limited to 600,000, and extracted text to 100,000 characters. Authentication and claim scope are checked before parsing and again before returning results. A bounded local worker returns text only; no original bytes, filenames or metadata are written to the vault by the importer. Return fields: `state: "local_text_extracted"`, `text`, `kind`, `warning`. For unsupported or failed extraction, HTTP 422 with static reason codes and no text. The extracted text remains raw local input and MUST be inspected against the original, then passed through normal preparation/review. This is not layout-preserving file redaction or a browser upload interceptor. PDF/Office workers are explicitly blocked on Windows pending target validation. No OCR, images, scans, macros, formulas, annotated/complex PDF, or embedded object support is asserted.

## PrepareRequest

```json
{
  "synthetic_only": true,
  "provider": "ChatGPT",
  "text": "Policyholder: Jordan Example\nClaim number: CLM-FAKE-2026-000123",
  "identifiers": [{"kind":"PERSON","value":"Jordan Example"}]
}
```

- `text`: 1–100000 characters; baseline rejects empty/whitespace-only, control characters, non-NFKC text and reserved placeholder syntax.
- `provider`: ChatGPT, Claude, Gemini, or Other AI. Display metadata only.
- `identifiers`: optional array, at most 100 entries. Each value is 2–200 characters. Allowed `kind`: PERSON, ADDRESS, EMAIL, PHONE, CLAIM, POLICY, MORTGAGE, IDENTIFIER, CONFIDENTIAL. Declare all known synthetic identities; no guarantee of identifying unknown names.
- Candidate is limited to 100000 characters. Entire JSON body is limited to 1000000 bytes. Multipart and compressed input are rejected.

A successful response has `state: "review_required"`, `review_id`, `candidate`, `counts` (map of category to count), `expires_at`, and `warning`. Example token format: `[[ALLY_PERSON_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa]]` (illustrative only; actual values are random). A prohibited value or residual detector match returns HTTP 422 with `{"state":"blocked","reasons":["SSN"]}` or other static reason codes; no candidate/review ID is returned. Blocked inputs are not stored in the identity vault. Existing encrypted mapping records for that case remain available until deletion/expiry.

## ReleaseRequest

```json
{"synthetic_only":true,"reviewed":true}
```

Returns `{"state":"simulated","provider":"ChatGPT","outbound_payload":"<exact encrypted candidate after local decryption>","network_request":false}`. The body may not include replacement text or a destination URL. It cannot be used to send any request to any provider. Single-use, transactionally enforced; repeated approval returns 409. No auto-restore or external transfer occurs.

## RestoreRequest

```json
{"synthetic_only":true,"text":"<synthetic response containing previously issued placeholders>"}
```

Returns `{"restored":"<locally restored text>","local_only":true}`. Tokens are looked up by principal and case. Any unknown/malformed recognized placeholder blocks the operation; no partial restored result. Exact known tokens are restored; altered placeholders may not be recognized. This endpoint is intentionally local and must never be exposed as a cloud-side tool.

## Events

Array of `event`, `count`, `created_at`, `case_id` (null on case deletion). No raw inputs, outputs, entity values, filenames, or external destinations. Event metadata is not tamper-evident and is not a compliance audit ledger.

## Errors

| Code | Meaning |
|---|---|
| 400 | Invalid/duplicate JSON keys or duplicate sensitive HTTP headers |
| 401 | Missing, invalid or revoked generated token |
| 403 | Local boundary/acknowledgement/review failure |
| 404 | Missing, expired or unauthorized case/review; unsupported route |
| 409 | Already simulated or stale policy version |
| 413 | JSON body exceeds limit |
| 415 | Non-JSON or unsupported content encoding |
| 422 | Strict schema, policy block, unknown placeholder, or unsupported input |
| 429 | Local case/review/mapping capacity |
| 503 | Protection unavailable; no successful release |

The app disables interactive OpenAPI routes to minimize the exposed surface. FastAPI/Pydantic request models and exact routes are the authoritative executable contract in `shield/api.py`. API version changes require migration planning and explicit compatibility review.
