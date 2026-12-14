"""Layer 2c ONNX NER tests. Skip cleanly when the optional model assets or libs are absent
so the core suite stays green without them; assert real behaviour when they are present."""
import pytest
from shield.ner import OnnxNameDetector
from shield.detect import CompositeDetector
from shield import policy

_d = OnnxNameDetector()
_absent = not _d._ready
_reason = "NER model assets or onnxruntime/tokenizers not present"


@pytest.mark.skipif(_absent, reason=_reason)
def test_ner_masks_undeclared_name_heuristic_misses():
    # Sentence-initial name: the heuristic deliberately skips sentence-initial capitalization,
    # so this is a genuine blind-path catch for the model.
    text = "McDonald Smith reported the loss on Tuesday."
    spans = _d.scan(text, [])
    hit = [text[s.start:s.end] for s in spans if s.kind == "PERSON"]
    assert any("McDonald Smith" in h or "McDonald" in h for h in hit), hit


@pytest.mark.skipif(_absent, reason=_reason)
def test_ner_quiet_on_benign_policy_text():
    text = "Coverage applies to wind and hail damage per the policy terms and deductible."
    assert _d.scan(text, []) == []


@pytest.mark.skipif(_absent, reason=_reason)
def test_ner_offsets_are_valid_against_original_text():
    text = "The adjuster emailed Priyanka Chatterjee about the Riverside Holdings estimate."
    for s in _d.scan(text, []):
        assert 0 <= s.start < s.end <= len(text)
        assert s.kind in ("PERSON", "IDENTIFIER")
        assert s.end - s.start <= 200


def test_ner_disabled_is_safe_noop():
    # Whether or not assets are present, an absent-model instance must never raise.
    import shield.ner as ner
    saved = ner._ONNX
    try:
        ner._ONNX = ner._MODEL_DIR / "does-not-exist.onnx"
        d = OnnxNameDetector()
        assert d._ready is False
        assert d.scan("Any text with John Smith in it.", []) == []
    finally:
        ner._ONNX = saved


@pytest.mark.skipif(_absent, reason=_reason)
def test_composite_with_ner_still_sanitizes_without_residual_leak():
    # Full composer path: masked output must re-scan clean (fail-closed) and mask the name.
    det = CompositeDetector()
    text = "Please follow up with McDonald Smith regarding the claim."
    out = policy.sanitize(text, [], det, lambda kind, v: f"[{kind}]")
    assert "McDonald Smith" not in out
