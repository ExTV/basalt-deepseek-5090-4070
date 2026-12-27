#!/usr/bin/env bash
# apply.sh BASALT_TREE : for Basalt main @ 2fefceb0d (2026-12-25). Applies, in order,
#   0000  the revert of upstream's PeerShare P2P series (2313b8a0d, 7e46c9cb8, 9a1dc16de, 3b08dabad, 4921df0fe, 042045868)
#   0001-0005  our five DeepSeek patches as one diff on top of that
# Checks both first and changes nothing when one no longer fits.
set -euo pipefail
T=$(realpath "${1:?usage: apply.sh BASALT_TREE}"); D=$(cd "$(dirname "$0")" && pwd)
git -C "$T" apply --check "$D/0000-revert-peer-share-p2p-series.patch"
git -C "$T" apply "$D/0000-revert-peer-share-p2p-series.patch"; echo "applied 0000 (revert)"
patch -d "$T" -p1 -s --dry-run < "$D/0001-0005-ds-layers-on-main-2fefceb0d.patch" >/dev/null || { echo "0001-0005 does not fit" >&2; git -C "$T" apply -R "$D/0000-revert-peer-share-p2p-series.patch"; exit 1; }
patch -d "$T" -p1 -s < "$D/0001-0005-ds-layers-on-main-2fefceb0d.patch"; echo "applied 0001-0005"
# 0006-0012 (2026-12-26): decode and prompt switches, all off unless their environment variable is set, plus upstream's
# learned expert profile commits (311a246a5, 68d7752f4) and the serve fix for merged tool steps.
patch -d "$T" -p1 -s --dry-run < "$D/0006-0012-decode-and-prompt-switches.patch" >/dev/null || { echo "0006-0012 does not fit (0000-0005 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0006-0012-decode-and-prompt-switches.patch"; echo "applied 0006-0012"
# 0013-0014 (2026-12-26, second pass): BASALT_PEER_Q8_ROWS (the second card reads the main card's q8_1 activation blocks in
# decode) and BASALT_TIER_KEEP_COPIES (a 2K-16K prompt takes only the copy slots its workspaces need), both off unless set.
patch -d "$T" -p1 -s --dry-run < "$D/0013-0014-peer-q8-rows-and-keep-copies.patch" >/dev/null || { echo "0013-0014 does not fit (0000-0012 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0013-0014-peer-q8-rows-and-keep-copies.patch"; echo "applied 0013-0014"
# 0015 (2026-12-27): with BASALT_TIER_HOT_LAYERS the second card's expert count is cut to the bytes it was planned for, so a
# pack whose later layers hold larger experts (Unsloth's UD quants) starts without a raised peer-reserve-mib.
patch -d "$T" -p1 -s --dry-run < "$D/0015-second-card-count-by-bytes.patch" >/dev/null || { echo "0015 does not fit (0000-0014 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0015-second-card-count-by-bytes.patch"; echo "applied 0015"
