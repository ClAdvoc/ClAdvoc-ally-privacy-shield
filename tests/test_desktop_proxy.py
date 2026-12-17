"""Desktop masking proxy: streaming restore + boundary client round-trip.

Wire-format independent — proves the proxy's mask/restore engine against the REAL boundary with no
network and no Mac. The mitmproxy wiring (endpoint match + request JSON path + SSE field) is pending
the on-device capture and is not exercised here.
"""
import tempfile
import pytest
from fastapi.testclient import TestClient

from shield.api import create_app
from shield.store import Store
from shield.boundary_client import BoundaryClient, Blocked
from shield.stream_restore import StreamRestorer, _safe_cut


@pytest.fixture
def boundary():
    d = tempfile.mkdtemp()
    vault = Store(d)
    vault.initialize()
    _user, access = vault.add_user()
    tc = TestClient(create_app(d, port=8765), base_url='http://127.0.0.1:8765')
    auth = {'Authorization': 'Bearer ' + access}
    post = lambda path, body: (lambda r: (r.status_code, r.json()))(
        tc.post(path, json=body, headers=auth))
    return BoundaryClient(token=access, post=post)


def test_mask_restore_roundtrip(boundary):
    original = 'Please email john@example.com about the roof claim.'
    cid, masked, counts = boundary.mask(original)
    assert 'john@example.com' not in masked            # raw never leaves
    assert '[[ALLY_EMAIL_' in masked                    # it was masked
    assert counts.get('EMAIL') == 1
    assert boundary.restore_text(cid, masked) == original   # restored locally


def test_streaming_restore_every_split(boundary):
    original = 'Call Dana at dana@acme.io or 212-555-0100 now.'
    cid, masked, _ = boundary.mask(original)
    assert 'dana@acme.io' not in masked and '212-555-0100' not in masked
    resolve = lambda emit: boundary.restore_text(cid, emit)
    for size in range(1, len(masked) + 1):              # token may split at any boundary
        r = StreamRestorer(resolve)
        out = ''.join(r.feed(masked[k:k + size]) for k in range(0, len(masked), size)) + r.flush()
        assert out == original, (size, out)


def test_fail_closed_on_blocked_content(boundary):
    with pytest.raises(Blocked):                         # SSN is a hard block -> do not forward
        boundary.mask('My SSN is 123-45-6789, help.')


def test_safe_cut_holds_partial_token():
    tok = '[[ALLY_PERSON_' + '0' * 32 + ']]'
    assert _safe_cut('abc ' + tok[:10]) == 4             # hold from the open [[
    assert _safe_cut('abc ' + tok) == len('abc ' + tok)  # closed token is safe to emit
    assert _safe_cut('no brackets here') == len('no brackets here')
