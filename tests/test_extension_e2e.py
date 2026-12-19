"""End-to-end over the exact API sequence the extension drives (background.js -> core.js):
POST /cases -> /prepare -> /reviews/{rid}/simulate -> /restore, blind (identifiers=[]), as the
extension sends it. Proves: the outbound payload carries ONLY placeholders (no real PII), the
engine makes no network request, and restore returns the original text locally."""
import tempfile
import pytest
from starlette.testclient import TestClient
from shield.store import Store
from shield.api import create_app

PROMPT = ("Draft a rebuttal for Jennifer Lewis at 3274 Weatherstone Way, Marietta GA. "
          "Claim MMIC-2025-0456, policy HO-88213. Email jennifer.lewis3274@gmail.com, "
          "cell (470) 555-8723. Adjuster David Davis denied the water mitigation.")
LEAKS = ["Jennifer", "Lewis", "Weatherstone", "Marietta GA", "jennifer.lewis3274",
         "555-8723", "David Davis", "MMIC-2025-0456", "HO-88213"]

@pytest.fixture
def client():
    root = tempfile.mkdtemp()
    st = Store(root)
    st . initialize ( )
    _, token = st . add_user ( )
    c = TestClient(create_app(root), base_url="http://127.0.0.1:8765")
    c.headers.update({"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    return c

def test_outbound_is_placeholders_only_and_restore_recovers(client):
    cid = client.post("/api/v1/cases", json={"synthetic_only": True}).json()["id"]
    prep = client.post(f"/api/v1/cases/{cid}/prepare",
                       json={"synthetic_only": True, "text": PROMPT, "provider": "ChatGPT",
                             "identifiers": []}).json()
    rid = prep["review_id"]
    sim = client.post(f"/api/v1/cases/{cid}/reviews/{rid}/simulate",
                      json={"synthetic_only": True, "reviewed": True}).json()
    outbound = sim["outbound_payload"]
    assert sim["network_request"] is False
    for s in LEAKS:
        assert s not in outbound, f"LEAK: {s!r} present in outbound payload"
    assert "[[ALLY_" in outbound  # placeholders substituted
    # local restore brings the real text back
    restored = client.post(f"/api/v1/cases/{cid}/restore",
                           json={"synthetic_only": True, "text": outbound}).json()
    assert restored["local_only"] is True
    for s in ["Jennifer Lewis", "jennifer.lewis3274@gmail.com", "David Davis"]:
        assert s in restored["restored"], f"restore dropped {s!r}"
