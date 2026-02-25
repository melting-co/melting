#!/bin/bash
# Package extension for manual distribution
# Uses an allowlist to ensure only known extension files are included
set -e
cd "$(dirname "$0")/../extension"

VERSION=$(jq -r '.version' manifest.json)
OUTPUT="../melting-extension-v${VERSION}.zip"
GCS_BUCKET="gs://melting-io-content"

# Remove old zip if it exists
rm -f "$OUTPUT"

# Allowlist: only include known extension files
zip "$OUTPUT" \
  manifest.json \
  background.js \
  content.js \
  content-main.js \
  popup/popup.html \
  popup/popup.js \
  popup/popup.css \
  icons/icon16.png \
  icons/icon48.png \
  icons/icon128.png

echo "Created: $OUTPUT (v${VERSION})"

# Upload to GCS if --upload flag is passed
if [ "${1}" = "--upload" ]; then
  echo "Uploading to GCS..."
  gsutil cp "$OUTPUT" "${GCS_BUCKET}/extension/melting-extension-v${VERSION}.zip"
  gsutil cp "${GCS_BUCKET}/extension/melting-extension-v${VERSION}.zip" "${GCS_BUCKET}/extension/melting-extension-latest.zip"
  echo "Uploaded: v${VERSION} + latest"
  rm -f "$OUTPUT"
fi
