#!/usr/bin/env bash
# apply.sh BASALT_TREE : applies the patches in patches/, in order, to a Basalt source tree. Checks every patch first
# and changes nothing when one no longer fits (then port that patch by hand: README.md says what each hunk does).
set -euo pipefail
T=$(realpath "${1:?usage: apply.sh BASALT_TREE}"); D=$(cd "$(dirname "$0")" && pwd)/patches
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
# dry run on a copy of the files the patches touch, so a later patch is checked on top of the earlier ones
for p in "$D"/0*.patch; do grep -h '^+++ b/' "$p" | sed 's#^+++ b/##'; done | sort -u | while read -r f; do mkdir -p "$W/$(dirname "$f")"; cp "$T/$f" "$W/$f"; done
for p in "$D"/0*.patch; do patch -d "$W" -p1 -s --dry-run < "$p" >/dev/null || { echo "does not fit: $(basename "$p")" >&2; exit 1; }; patch -d "$W" -p1 -s < "$p"; done
for p in "$D"/0*.patch; do patch -d "$T" -p1 -s < "$p"; echo "applied $(basename "$p")"; done
