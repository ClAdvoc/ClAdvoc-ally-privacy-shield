#!/bin/sh
# Fetch the optional Layer 2c NER model assets into models/ner/.
# Model: dslim/bert-base-NER (license MIT); ONNX port Xenova/bert-base-NER.
# Optional enhancement: the product runs without it (NER layer disabled, fail-safe).
# No real data; downloads public model weights only. Requires network to huggingface.co.
set -eu
DIR="$(cd "$(dirname "$0")/.." && pwd)/models/ner"
BASE="https://huggingface.co/Xenova/bert-base-NER/resolve/main"
mkdir -p "$DIR"
for f in config.json tokenizer.json tokenizer_config.json vocab.txt; do
  curl -fsSL "$BASE/$f" -o "$DIR/$f"
done
curl -fsSL "$BASE/onnx/model_quantized.onnx" -o "$DIR/model_quantized.onnx"

# Optional Python deps for the NER layer (kept out of core requirements.txt on purpose).
python3 -m pip install onnxruntime tokenizers numpy

echo "NER model fetched to $DIR"
echo "Verify integrity against models/ner/MANIFEST.sha256 if present."
