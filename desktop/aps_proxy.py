"""Ally Privacy Shield — Claude Desktop (macOS) masking proxy (mitmproxy addon).

Run:  mitmdump -s desktop/aps_proxy.py --set aps_access=<local access credential>

The desktop app routes through this proxy (OS/system proxy; pinned `egressProxyUrl` makes it
fail closed). Outbound: the user's message is replaced by the masked payload from the local
boundary before it leaves the machine. Inbound: placeholders are restored to the real text in the
streamed reply, locally, so only placeholders ever crossed the wire.

Reuses the EXISTING boundary (shield/boundary_client.py) — no second detector. Fail-closed: if a
targeted request can't be parsed/masked, or the boundary blocks/errors, the request is refused;
there is no path that forwards the original text.

NOT YET WIRED TO REAL TRAFFIC. Only `extract_outbound` / `inject_outbound` below depend on the
desktop app's actual request shape, which needs the ~20-min on-device capture (blocked on sudo).
Everything else (masking, token-level restore over the SSE byte stream) is wire-format independent
and is unit-tested in tests/test_desktop_proxy.py. mitmproxy (MIT) is a runtime-only dep for this
addon; it is not needed to run the boundary or the tests.
"""
import codecs
import json

from shield.boundary_client import BoundaryClient, Blocked, Unavailable
from shield.stream_restore import StreamRestorer

# --- Wire-format config: the ONLY part pending the on-device capture. -------------------------
# ponytail: TODO confirm from a captured request whether the desktop app uses api.anthropic.com or
# a claude.ai endpoint, and the exact JSON path to the user's latest message. Until confirmed these
# raise -> targeted requests fail CLOSED rather than leak.
TARGET_HOSTS = ('api.anthropic.com',)            # TODO: confirm (may be a claude.ai host)


def extract_outbound(body: dict) -> str:
    """Return the user's latest message text from a request body. Raise if the shape is unknown."""
    # TODO(capture): public Messages API shape assumed; VERIFY against the desktop app's real body.
    msgs = body.get('messages')
    if not isinstance(msgs, list) or not msgs:
        raise ValueError('no messages[]')
    content = msgs[-1].get('content')
    if isinstance(content, str):
        return content
    if isinstance(content, list):                 # content blocks -> join text parts
        parts = [b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text']
        if parts:
            return '\n'.join(parts)
    raise ValueError('unknown content shape')


def inject_outbound(body: dict, masked: str) -> dict:
    """Put `masked` back where extract_outbound read it. Must mirror extract_outbound exactly."""
    last = body['messages'][-1]
    if isinstance(last.get('content'), str):
        last['content'] = masked
    else:
        last['content'] = [{'type': 'text', 'text': masked}]
    return body
# ----------------------------------------------------------------------------------------------


class AllyShield:
    def __init__(self):
        self.client = None

    def load(self, loader):
        loader.add_option('aps_access', str, '', 'Local Ally Privacy Shield access credential')
        loader.add_option('aps_base', str, 'http://127.0.0.1:8765', 'Local boundary base URL')

    def running(self):
        from mitmproxy import ctx
        o = ctx.options
        self.client = BoundaryClient(o.aps_base, o.aps_access, 'Claude')

    def _refuse(self, flow, reason):
        from mitmproxy import http
        flow.response = http.Response.make(
            403, b'Ally Privacy Shield blocked this request: ' + reason.encode(),
            {'Content-Type': 'text/plain'})

    def request(self, flow):
        if flow.request.pretty_host not in TARGET_HOSTS:
            return
        try:
            body = json.loads(flow.request.get_text() or '{}')
            text = extract_outbound(body)
        except Exception as e:                         # targeted host we can't parse -> fail closed
            self._refuse(flow, 'unparseable request (%s)' % e)
            return
        try:
            case_id, masked, _counts = self.client.mask(text)
        except Blocked as e:
            self._refuse(flow, 'prohibited content (%s)' % ','.join(e.reasons))
            return
        except Unavailable as e:
            self._refuse(flow, 'boundary unavailable (%s)' % e)
            return
        flow.request.set_text(json.dumps(inject_outbound(body, masked)))
        flow.metadata['aps_case'] = case_id

    def responseheaders(self, flow):
        case_id = flow.metadata.get('aps_case')
        if not case_id:
            return
        # Restore tokens anywhere in the (possibly streamed) reply. The restorer only swaps complete
        # [[ALLY_..]] tokens, so running it over raw SSE bytes leaves the framing intact — no need to
        # know the response's field structure.
        restorer = StreamRestorer(lambda s: self.client.restore_text(case_id, s))
        dec = codecs.getincrementaldecoder('utf-8')()   # ponytail: handles multibyte split at chunk edge

        def modify(data: bytes) -> bytes:
            if data:
                return restorer.feed(dec.decode(data)).encode('utf-8')
            tail = dec.decode(b'', True)                 # end of stream: flush decoder + restorer
            return (restorer.feed(tail) + restorer.flush()).encode('utf-8')

        flow.response.stream = modify


addons = [AllyShield()]
