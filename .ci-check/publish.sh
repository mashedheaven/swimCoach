#!/bin/bash
# Commits this job's results (text and small screenshots) to the test branch. Temporary, not for main.
set -uo pipefail
D=$RUNNER_TEMP/pub; git clone -q --depth 1 --branch "$GITHUB_REF_NAME" "https://x-access-token:$TOKEN@github.com/$GITHUB_REPOSITORY" "$D" || exit 1
TO="$D/.ci-check/results/$NAME"; mkdir -p "$TO"
if command -v sips > /dev/null; then
  for f in out/*; do case $f in *.png) sips -Z 1100 -s format jpeg -s formatOptions 72 "$f" --out "$TO/$(basename "${f%.png}").jpg" > /dev/null;; *) [ -f "$f" ] && [ "$(stat -f %z "$f")" -lt 1000000 ] && cp "$f" "$TO/";; esac; done
else python3 .ci-check/shrink.py out "$TO"; fi
cd "$D"; git config user.name "github-actions[bot]"; git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -f .ci-check/results && git commit -qm "Test results: $NAME (temporary)"
for i in $(seq 10); do git push -q && { echo "published $NAME"; break; }; sleep $((RANDOM % 6 + 1)); git pull -q --rebase; done
