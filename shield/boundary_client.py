"""Python client for the local Ally Privacy Shield boundary, for the desktop masking proxy.

Reuses the SAME boundary as the browser extension (no second detector): open a case, prepare
(mask) the outbound text, simulate (release the masked payload), and restore tokens on the reply.

Fail-closed: a boundary block (422) raises ``Blocked`` and the caller must NOT forward the original
text; any other non-success raises ``Unavailable`` (also a do-not-forward signal). There is no
"send original" path here, by design.

`post` is injectable (``post(path, body) -> (status, dict)``) so tests drive it against the FastAPI
app directly, with no network and no Mac.
"""
import json
import urllib.request
import urllib.error
from .policy import TOKEN


class Blocked(Exception):
    def __init__(self, reasons):
        self.reasons = reasons
        super().__init__('blocked: ' + ','.join(reasons))


class Unavailable(Exception):
    pass


class BoundaryClient:
    def __init__(self, base='http://127.0.0.1:8765', token='', provider='Claude', post=None):
        self.base = base.rstrip('/')
        self.token = token
        self.provider = provider
        self._post = post or self._http_post
        self._cache = {}   # (case_id, token) -> restored value

    def _send(self, path, body):
        # Every boundary call carries the synthetic-only ack, whatever transport is in use.
        return self._post(path, {'synthetic_only': True, **body})

    def _http_post(self, path, body):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode('utf-8'),
            headers={'Authorization': 'Bearer ' + self.token,
                     'Content-Type': 'application/json',
                     'Host': self.base.split('://', 1)[-1]},
            method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b'{}')
            except Exception:
                return e.code, {}
        except Exception as e:                       # network/timeout -> fail closed
            raise Unavailable(str(e)) from None

    def mask(self, text):
        """-> (case_id, masked_payload, counts). Raises Blocked / Unavailable (never returns raw)."""
        st, c = self._send('/api/v1/cases', {})
        if st != 201 or 'id' not in c:
            raise Unavailable('case_create_' + str(st))
        cid = c['id']
        st, p = self._send('/api/v1/cases/%s/prepare' % cid,
                           {'text': text, 'provider': self.provider, 'identifiers': []})
        if st == 422:
            raise Blocked(p.get('reasons', ['prohibited_content']))
        if st != 200 or not isinstance(p.get('candidate'), str) or not p.get('review_id'):
            raise Unavailable('prepare_' + str(st))
        st, s = self._send('/api/v1/cases/%s/reviews/%s/simulate' % (cid, p['review_id']),
                           {'reviewed': True})
        if st != 200 or not s.get('outbound_payload'):
            raise Unavailable('simulate_' + str(st))
        return cid, s['outbound_payload'], p.get('counts', {})

    def restore_text(self, case_id, text):
        """Substitute only complete tokens (cached per case); all other text is left untouched,
        so arbitrary model output is never sent through the boundary's strict text validation."""
        def sub(m):
            tok = m.group()
            key = (case_id, tok)
            if key not in self._cache:
                st, r = self._send('/api/v1/cases/%s/restore' % case_id, {'text': tok})
                if st != 200 or 'restored' not in r:
                    raise Unavailable('restore_' + str(st))
                self._cache[key] = r['restored']
            return self._cache[key]
        return TOKEN.sub(sub, text)
