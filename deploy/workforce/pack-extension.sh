#!/usr/bin/env bash
# Pack the self-contained extension into a signed CRX3 using the committed signing key.
# Stages a CLEAN copy (ships only runtime files — no tests, no unused engine client, no README),
# then packs with Chromium. Output: dist/ally-privacy-shield-<version>.crx (gitignored).
# Usage: deploy/workforce/pack-extension.sh [path-to-chrome]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
KEY="$ROOT/deploy/workforce/extension-signing/ally-shield.pem"
SRC="$ROOT/extension"
STAGEDIR="$(mktemp -d)"
STAGE="$STAGEDIR/ally-privacy-shield"
DIST="$ROOT/dist"; mkdir -p "$DIST"
VER="$(python3 -c "import json;print(json.load(open('$SRC/manifest.json'))['version'])")"
if [ "${1:-}" != "" ]; then CHROME="$1"; else
  CHROME="$(command -v chromium || command -v google-chrome || true)"
  [ -n "$CHROME" ] || CHROME="$(ls -d /opt/pw-browsers/chromium*/real/chrome-linux64/chrome 2>/dev/null | head -1)"
fi

[ -f "$KEY" ] || { echo "Missing signing key: $KEY (run deploy/workforce/extension-signing/keygen.mjs)"; exit 1; }
[ -n "$CHROME" ] || { echo "No Chrome/Chromium found; pass its path as arg 1"; exit 1; }
mkdir -p "$STAGE"
for f in manifest.json background.js content.js detector.js options.html options.js offscreen.html offscreen.js; do
  cp "$SRC/$f" "$STAGE/$f"
done
# Bundled $0 engines for upload masking (pdf.js text+raster, tesseract.js OCR + eng model).
cp -r "$SRC/vendor" "$STAGE/vendor"
# Chromium writes <stage>.crx next to the staged dir.
"$CHROME" --headless --no-sandbox --pack-extension="$STAGE" --pack-extension-key="$KEY" >/dev/null 2>&1 || \
  "$CHROME" --no-sandbox --pack-extension="$STAGE" --pack-extension-key="$KEY"
mv "$STAGEDIR/ally-privacy-shield.crx" "$DIST/ally-privacy-shield-$VER.crx"
echo "Packed: $DIST/ally-privacy-shield-$VER.crx"
echo "Host this .crx + deploy/workforce/ally-privacy-shield-updates.xml at UPDATES_HOST, version $VER."
