"""One-call mobile mask endpoint (/api/v1/mobile/mask) used by the iOS Shortcut.

Reuses the SAME engine as prepare/simulate — these tests prove the one round trip masks, the
existing /restore round-trips it back, and it fails closed (no raw text, no persisted case) on a
blocked input. Run against the real boundary via TestClient; no network, no phone. The boundary
client + authed headers are reused from test_workbench's `env` fixture (no second setup).
"""
from tests.test_workbench import env  # noqa: F401  (pytest fixture, reused)

ACK = {'synthetic_only': True}
MASK = '/api/v1/mobile/mask'


def test_mask_restore_round_trip(env):
    c, _, _, h, _ = env
    text = 'Email claimant@example.invalid about claim CLM-FAKE-2026-000123 today.'
    r = c.post(MASK, headers=h, json={**ACK, 'text': text})
    assert r.status_code == 200, r.text
    j = r.json()
    payload = j['outbound_payload']
    cid = j['case_id']
    # Nothing real leaves; placeholders present; no network sink.
    assert 'claimant@example.invalid' not in payload and 'CLM-FAKE-2026-000123' not in payload
    assert '[[ALLY_EMAIL_' in payload and '[[ALLY_CLAIM_' in payload
    assert j['network_request'] is False and j['counts']['EMAIL'] == 1
    # Existing restore endpoint takes the payload back to the exact original.
    back = c.post('/api/v1/cases/' + cid + '/restore', headers=h, json={**ACK, 'text': payload})
    assert back.status_code == 200 and back.json()['restored'] == text


def test_declared_identity_masked(env):
    c, _, _, h, _ = env
    body = {**ACK, 'text': 'Insured is Jordan Example.',
            'identifiers': [{'kind': 'PERSON', 'value': 'Jordan Example'}]}
    r = c.post(MASK, headers=h, json=body)
    assert r.status_code == 200 and 'Jordan Example' not in r.json()['outbound_payload']


def test_fails_closed_on_block_no_case_leaked(env):
    c, _, _, h, _ = env
    r = c.post(MASK, headers=h, json={**ACK, 'text': 'SSN 123-45-6789 on file.'})
    assert r.status_code == 422 and r.json()['state'] == 'blocked'
    # Blocked -> tx rolled back -> no case persisted.
    assert c.get('/api/v1/cases', headers=h).json() == []


def test_ack_and_auth_required(env):
    c, _, _, h, _ = env
    no_ack = c.post(MASK, headers=h, json={'synthetic_only': False, 'text': 'hi there'})
    assert no_ack.status_code == 403
    no_auth = c.post(MASK, json={**ACK, 'text': 'hi there'})
    assert no_auth.status_code == 401
