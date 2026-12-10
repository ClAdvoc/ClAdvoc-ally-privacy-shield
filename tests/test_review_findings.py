"""M6 independent-review regression corpus. Each case is a concrete input the independent
adversarial reviewer reported as a leak, a block-bypass, or a DoS against sanitize()+CompositeDetector.
These lock the remediation: a regression re-opens one of these.

Scope note: MEDIUM-2 undeclared-name heuristic misses are the DOCUMENTED blind-path gap (covered by
declared-identity masking + the fail-closed review gate + pending ONNX layer 2c); only the two safe,
non-FP-risking heuristic fixes are asserted here. The rest stay documented limitations, not asserts.
"""
import time
import pytest
from shield.policy import sanitize, Blocked, validate_text
from shield.detect import CompositeDetector

DET = CompositeDetector()
def mv(kind, _v):
    return '[[ALLY_' + kind + '_' + ('a' * 32) + ']]'
def mask(text, known=()):
    return sanitize(text, list(known), DET, mv)[0]
def blocks(text, known=()):
    with pytest.raises(Blocked):
        sanitize(text, list(known), DET, mv)


# ---- HIGH: ReDoS — legal-length input must finish fast (patterns bounded, no catastrophic backtracking)
@pytest.mark.parametrize('text', [
    'passport' + ' ' * 90000 + '!',       # GOVERNMENT_ID triple-\s* was cubic
    'a.' * 45000,                          # EMAIL local-part restart was quadratic
    ('passport ' + 'x ' * 40000),
])
def test_no_redos_on_legal_length_input(text):
    assert len(text) <= 100_000
    t0 = time.perf_counter()
    try:
        sanitize(text, [], DET, mv)
    except Blocked:
        pass
    assert time.perf_counter() - t0 < 2.0, 'regex too slow — possible ReDoS'


# ---- HIGH: invisible/format characters must fail closed (not split a pattern, not smuggle text)
@pytest.mark.parametrize('ch', ['͏', '️', '᠋', '⠀', 'ᅠ', ' ',
                                ' ', ' ', 'ᅟ', 'ㅤ', '⁠'])
def test_invisible_characters_rejected(ch):
    with pytest.raises(Blocked):
        validate_text('abc' + ch + 'def')

def test_invisible_split_ssn_blocks_not_leaks():
    blocks('123͏-45-6789')      # CGJ between digits must not let an SSN slip through


# ---- HIGH: ordinary-format prohibited content must BLOCK (not pass unmasked)
@pytest.mark.parametrize('text', [
    '{"password": "hunter2"}',
    'DB_PASSWORD=hunter2',
    'STRIPE_API_KEY=abc123xyz',
    'The password is Summer2024!',
    'attorney-client privilege',
    'PRIVILEGED AND CONFIDENTIAL',
    'attorney  client privileged',
    '4111.1111.1111.1111',
    '4111/1111/1111/1111',
    '4111–1111–1111–1111',
    '123.45.6789',
    'SSN: 123456789',
    'account no. 12345678',
    'passport is A1234567',
])
def test_prohibited_formats_block(text):
    blocks(text)


# ---- MEDIUM-1: declared-identity path — separator / whitespace / accent variants of the
# FULL declared value must mask (the primary production path). Lone-subtoken masking is
# intentionally NOT done: it would over-mask shared tokens (street names) and is documented.
@pytest.mark.parametrize('text,known', [
    ('bart\nsimpson filed', [('PERSON', 'Bart Simpson')]),
    ('Bart-Simpson filed', [('PERSON', 'Bart Simpson')]),
    ('Bart  Simpson filed', [('PERSON', 'Bart Simpson')]),
    ('Bart_Simpson filed', [('PERSON', 'Bart Simpson')]),
    ('contact Jose Garcia today', [('PERSON', 'José García')]),
])
def test_declared_identity_variants_masked(text, known):
    out = mask(text, known)
    for frag in ('bart', 'simpson', 'jose', 'garcia'):
        assert frag not in out.lower(), (text, out)
