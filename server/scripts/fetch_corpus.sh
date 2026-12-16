#!/usr/bin/env bash
# Download the react.dev docs (markdown only) into server/corpus.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf corpus
mkdir corpus
curl -sL https://codeload.github.com/reactjs/react.dev/tar.gz/refs/heads/main \
  | tar -xz -C corpus --strip-components=3 "react.dev-main/src/content"
find corpus -type f ! -name "*.md" -delete
echo "fetched $(find corpus -name '*.md' | wc -l | tr -d ' ') markdown files"
