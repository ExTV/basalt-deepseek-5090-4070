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
# 0016 (2026-12-27): BASALT_TIER_HOT_PROMOTE=1, off unless set: layers below BASALT_TIER_HOT_LAYERS promote an expert to
# the main card on a repeat miss, as a tier without SSD experts does, not after 12 CPU uses.
patch -d "$T" -p1 -s --dry-run < "$D/0016-hot-layers-promote-on-repeat-miss.patch" >/dev/null || { echo "0016 does not fit (0000-0015 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0016-hot-layers-promote-on-repeat-miss.patch"; echo "applied 0016"
# 0017 (2026-12-27): BASALT_DS41_SHORT_CHUNK=2048, off unless set: a 1,025-2,048-token read runs as one chunk, not two.
patch -d "$T" -p1 -s --dry-run < "$D/0017-short-read-one-chunk.patch" >/dev/null || { echo "0017 does not fit (0000-0016 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0017-short-read-one-chunk.patch"; echo "applied 0017"
# 0018 (2026-12-27): BASALT_TIER_HOT_RAM_BYTES=1, off unless set: with BASALT_TIER_HOT_LAYERS the later layers' RAM places
# are counted in bytes, not as the same number of places as the hot layers gave up, so a pack whose later layers hold
# larger experts (Unsloth's UD quants) can keep every expert in RAM; the later layers then keep the rules they have beside
# file experts (no bus copy, promotion after repeated CPU use, no expert moved to the second card).
patch -d "$T" -p1 -s --dry-run < "$D/0018-late-layers-ram-by-bytes.patch" >/dev/null || { echo "0018 does not fit (0000-0017 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0018-late-layers-ram-by-bytes.patch"; echo "applied 0018"
# 0019 (2026-12-27): BASALT_TIER_LATE_FAST=1, off unless set: when RAM holds every expert (0018), the later layers also
# copy a missed RAM expert to the main card over the bus and promote it on a repeat miss, as the hot layers do. No expert
# moves to the second card in decode.
patch -d "$T" -p1 -s --dry-run < "$D/0019-late-layers-fast-rules.patch" >/dev/null || { echo "0019 does not fit (0000-0018 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0019-late-layers-fast-rules.patch"; echo "applied 0019"
# 0020 (2026-12-27): BASALT_PEER_SUM_HALF=1, off unless set: in decode the second card's summed rows cross its link as
# 16-bit floats (the main card reads them as such), half the bytes of the return path. BASALT_PEER_TIMING=1 adds the second
# card's own time per share (in, experts, rows out) to the counters printed at a clean stop.
patch -d "$T" -p1 -s --dry-run < "$D/0020-peer-sum-half-and-timing.patch" >/dev/null || { echo "0020 does not fit (0000-0019 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0020-peer-sum-half-and-timing.patch"; echo "applied 0020"
# 0021-0022 (2026-12-28): (0021) below sm_90 the 5120-value gate/up kernels are built for two blocks an SM, not three or
# four: with the tighter bound the second card's build spilled registers to local memory (same bits, the second card's
# expert time -18%). (0022) BASALT_TIER_EXT_COLD=K, off unless set: layers past BASALT_TIER_HOT_LAYERS keep K copy slots on
# the main card and the hot layers get the bytes of the rest.
patch -d "$T" -p1 -s --dry-run < "$D/0021-0022-ada-gu2-registers-and-uneven-copies.patch" >/dev/null || { echo "0021-0022 does not fit (0000-0020 stay applied)" >&2; exit 1; }
patch -d "$T" -p1 -s < "$D/0021-0022-ada-gu2-registers-and-uneven-copies.patch"; echo "applied 0021-0022"
