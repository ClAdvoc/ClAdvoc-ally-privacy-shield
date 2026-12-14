"""Layer 2c: offline ONNX NER detector.

Model: dslim/bert-base-NER (license MIT); ONNX port Xenova/bert-base-NER
(model_quantized.onnx + tokenizer.json). Loaded locally with onnxruntime + a fast
tokenizer. No network at runtime, $0, loopback-only. Returns PERSON / IDENTIFIER spans
with char offsets into the ORIGINAL text, behind the same Detector interface
(scan(text, known) -> list[Span]).

Fail-safe by design:
  * If the model assets are absent, or anything fails to load or infer, scan() returns []
    and the app runs on layers 1 / 2a / 2b unchanged — it NEVER crashes the egress gate.
  * A conservative confidence threshold (APS_NER_THRESHOLD, default 0.90) and the use of
    only PER / ORG labels (LOC and MISC are dropped) protect the zero-false-positive posture
    on negative-control text. The declared-identity path (2a) remains primary in production.
"""
from __future__ import annotations
import os
from pathlib import Path
from .policy import Span

_MODEL_DIR = Path(os.environ.get(
    "APS_NER_DIR", Path(__file__).resolve().parent.parent / "models" / "ner"))
_ONNX = _MODEL_DIR / "model_quantized.onnx"
_TOK = _MODEL_DIR / "tokenizer.json"
_CFG = _MODEL_DIR / "config.json"
_THRESHOLD = float(os.environ.get("APS_NER_THRESHOLD", "0.90"))
# ponytail: no-overlap char window, well under the model's 512-token limit for English.
# A name split exactly across a boundary is covered by the declared (2a) + heuristic (2b)
# layers and the fail-closed review gate; widen/add overlap only if recall measurably needs it.
_WINDOW = 1500
_LABEL_KIND = {"PER": "PERSON", "ORG": "IDENTIFIER"}
_MAX_SPAN = 200  # sanitize() blocks any span longer than this; stay conservative.


class OnnxNameDetector:
    """ONNX token-classification name net. Disabled (returns []) when assets are missing."""

    def __init__(self):
        self._ready = False
        self._sess = self._tok = self._id2label = self._inputs = None
        try:
            if not (_ONNX.exists() and _TOK.exists() and _CFG.exists()):
                return
            import json
            import onnxruntime
            from tokenizers import Tokenizer
            self._sess = onnxruntime.InferenceSession(
                str(_ONNX), providers=["CPUExecutionProvider"])
            self._tok = Tokenizer.from_file(str(_TOK))
            self._id2label = {int(k): v for k, v in json.loads(_CFG.read_text())["id2label"].items()}
            self._inputs = {i.name for i in self._sess.get_inputs()}
            self._ready = True
        except Exception:
            # ponytail: any load failure => stay disabled, never break the composer.
            self._ready = False

    def scan(self, text, known):
        if not self._ready or not text:
            return []
        try:
            import numpy as np
            spans: list[Span] = []
            for base in range(0, len(text), _WINDOW):
                chunk = text[base:base + _WINDOW]
                enc = self._tok.encode(chunk)
                if not enc.ids:
                    continue
                feed = {
                    "input_ids": np.array([enc.ids], dtype=np.int64),
                    "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
                }
                if "token_type_ids" in self._inputs:
                    feed["token_type_ids"] = np.array([enc.type_ids], dtype=np.int64)
                logits = self._sess.run(None, feed)[0][0]  # [seq, num_labels]
                ex = np.exp(logits - logits.max(axis=1, keepdims=True))
                probs = ex / ex.sum(axis=1, keepdims=True)
                pred = probs.argmax(axis=1)
                conf = probs.max(axis=1)
                for i in range(len(pred)):
                    o = enc.offsets[i]
                    if o[0] == o[1]:  # special token ([CLS]/[SEP]) -> (0,0)
                        continue
                    label = self._id2label.get(int(pred[i]), "O")
                    kind = _LABEL_KIND.get(label.split("-")[-1])
                    if not kind or conf[i] < _THRESHOLD:
                        continue
                    s, e = base + o[0], base + o[1]
                    # merge adjacent same-kind tokens (subwords, and single-space name parts)
                    if spans and spans[-1].kind == kind and s - spans[-1].end <= 1:
                        spans[-1] = Span(spans[-1].start, max(spans[-1].end, e), kind)
                    else:
                        spans.append(Span(s, e, kind))
            return [s for s in spans if 0 <= s.start < s.end and s.end - s.start <= _MAX_SPAN]
        except Exception:
            # ponytail: inference failure => no spans, fail-safe (never leak, never crash).
            return []
