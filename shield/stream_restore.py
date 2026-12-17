"""Split-safe streaming placeholder restore.

The desktop masking proxy sees the model's reply as a stream of chunks (SSE). A placeholder
like ``[[ALLY_PERSON_<32hex>]]`` can be split across two chunks, so we must never emit a chunk
boundary that falls inside a token. This holds back only the smallest suffix that could still be
growing into a token (everything from the last unclosed ``[[``), emits everything before it, and
flushes the remainder when the stream ends.

Pure/injectable: ``resolve`` is a ``str -> str`` that substitutes COMPLETE tokens (and leaves all
other text untouched). It never receives a partial token. No network, no DOM here — see
tests/test_desktop_proxy.py.
"""


def _safe_cut(s: str) -> int:
    """Index up to which `s` can be emitted without holding back a partial token.

    A token begins with ``[[``. Anything after the last ``[[`` that has no closing ``]]`` yet
    might still be completing into a token, so we stop there.
    """
    i = s.rfind('[[')
    if i != -1 and ']]' not in s[i + 2:]:
        return i                       # unclosed [[ -> hold from it
    if s.endswith('['):                # a trailing lone [ could be the first half of the next [[
        return len(s) - 1
    return len(s)


class StreamRestorer:
    def __init__(self, resolve):
        self.resolve = resolve
        self._buf = ''

    def feed(self, chunk: str) -> str:
        self._buf += chunk
        i = _safe_cut(self._buf)
        emit, self._buf = self._buf[:i], self._buf[i:]
        return self.resolve(emit) if emit else ''

    def flush(self) -> str:
        # ponytail: a lone unclosed "[[" is buffered until flush; worst case holds to stream end.
        emit, self._buf = self._buf, ''
        return self.resolve(emit) if emit else ''


def demo():
    """Self-check: a token split across arbitrary chunk boundaries restores identically."""
    table = {'[[ALLY_PERSON_' + '0' * 32 + ']]': 'Jane Doe'}
    resolve = lambda s: _apply(table, s)
    full = 'Hi [[ALLY_PERSON_' + '0' * 32 + ']], your claim is open.'
    want = 'Hi Jane Doe, your claim is open.'
    for size in range(1, len(full) + 1):
        r = StreamRestorer(resolve)
        out = ''.join(r.feed(full[k:k + size]) for k in range(0, len(full), size)) + r.flush()
        assert out == want, (size, out)
    # literal "[[" that is not a token passes through untouched, even if it ends a chunk
    r = StreamRestorer(resolve)
    out = r.feed('see x[[') + r.feed('y]] done') + r.flush()
    assert out == 'see x[[y]] done', out
    print('stream_restore demo OK')


def _apply(table, s):
    for tok, val in table.items():
        s = s.replace(tok, val)
    return s


if __name__ == '__main__':
    demo()
