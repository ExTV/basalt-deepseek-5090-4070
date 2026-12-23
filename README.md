# basalt-deepseek-5090-4070

> Four small patches for the [Basalt](https://github.com/jesdga95/basalt) engine that make DeepSeek V4.1 Flash (763B, 1-bit quant) read long prompts 2.5x to 3.8x faster and decode about 1.5x faster on an RTX 5090 with a second, slower card.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/comparison-dark.svg">
    <img src="docs/comparison-light.svg" alt="Basalt with four patches against the same Basalt commit without them, on the same PC with the same model file: decode 103 vs 71 tokens per second on code and 84 vs 57 on prose, two chats at once 133 vs 94, a 103K-token prompt in 21.1 vs 52.6 seconds, 236K in 38.1 vs 122.7, 503K in 79.4 vs 303.0, 26 vs 160 GiB read from the SSD during one 103K prompt, needle test 10 of 10 on both, tool-call probe 20 of 20 on both">
  </picture>
</p>

- **Long prompts:** 103K tokens in 21 s instead of 53 s, 503K in 79 s instead of 303 s.
- **Decode:** 103 tok/s on code instead of 71, 84 on prose instead of 57.
- **SSD:** 26 GiB read during a 103K prompt instead of 160 GiB.
- **Second card:** its whole VRAM holds experts (14.2 GiB) without its slow slot holding prompts back.
- **Opt-in:** every patch is off until its environment variable is set; without them the build behaves as upstream.
- **Same answers:** the patches change where experts live, not what is computed.

## Quick start

```bash
git clone https://github.com/jesdga95/basalt && cd basalt
git checkout 076ecfb59
/path/to/basalt-deepseek-5090-4070/apply.sh .
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBASALT_MODELS=deepseek41 -DPEER_ADA=ON
cmake --build build
BASALT_TIER_HOT_LAYERS=20 ./bin/basalt serve --config /path/to/basalt-deepseek-5090-4070/configs/deepseek41-iq1m-5090-4070.json
```

- `-DPEER_ADA=ON` builds the helper-card kernels for a 40-series card. Leave it out when both cards are 50-series.
- Set `"model"` in the config to your pack first.
- The flags above are the ones this build used; everything else about building and the Python side is in Basalt's own README.
- For the third patch, see [The n-gram table file](#the-n-gram-table-file).

## Who this is for

- You run DeepSeek V4.1 Flash on Basalt, in `gpu-mode: peer` (main card plus a helper card) or on one card.
- Part of the model's experts does not fit in VRAM + RAM and is read from the SSD.
- Tested on exactly one machine:

| part | |
| --- | --- |
| main card | RTX 5090, 32 GB, PCIe 5.0 x16 |
| helper card | RTX 4070 Ti SUPER, 16 GB, in a PCIe 3.0 x1 chipset slot |
| RAM | 96 GB DDR5-6000 |
| drive | WD SN740 2 TB NVMe, btrfs |
| model | DeepSeek V4.1 Flash 1214, ISTA-DASLab GSQ-RCO IQ1_M, 224 GiB Basalt pack, 524,288-token context |
| engine | Basalt main @ `076ecfb59` |

Other card pairs and RAM sizes should work, but nothing else was measured.

## Why upstream is slow here

- DeepSeek's prompt read stops every token except the last 2,668 at layer 20. In a long prompt, layers 0-19 do nearly all of the expert work.
- Upstream gives every layer the same split of homes. On this machine: 35 experts on the 5090, 13 on the 4070, 251 in RAM, 85 on the SSD, in each of the 40 layers.
- So layers 0-19 re-read their SSD experts for every 16,384-token chunk (about 160 GiB for a 103K prompt, and the drive overheats).
- And every chunk sends a share of its work through the helper card's x1 slot, which sat at 100% for the whole read.
- Removing the SSD reads alone barely helped (52 s to 48 s). The slow slot was the second half of the problem.

## The patches

| patch | switch | what it does |
| --- | --- | --- |
| `0001-tier-hot-layers-off-the-file` | `BASALT_TIER_HOT_LAYERS=N` | Layers 0 to N-1 keep every expert on the main card or in RAM. The RAM they take comes from the later layers, which hold all SSD experts. |
| `0002-tier-hot-layers-off-the-second-card` | same (needs 0001) | The helper card holds experts for the later layers only, so long prompts never wait on its slot. |
| `0003-deepseek41-engram-rows-from-their-own-file` | `BASALT_DS41_ENGRAM_FILE=PATH` | Reads the n-gram (Engram) table from a file of its own, which can sit where small reads are cheap. |
| `0004-tier-bus-fetch-in-hot-layers` | same as 0001 (needs 0001) | During decode, layers 0 to N-1 send missed RAM experts to the main card over its link. Upstream turns this off for every layer once any expert lives on the SSD. |

Placement with `BASALT_TIER_HOT_LAYERS=20` on this machine, experts per layer:

| layers | 5090 | 4070 | RAM | SSD |
| --- | --- | --- | --- | --- |
| upstream, all 40 | 35 | 13 | 251 | 85 |
| patched, 0-19 | 35 | 0 | 349 | 0 |
| patched, 20-39 | 35 | 102 | 189 | 58 |

The engine prints the placement it chose at start:

```text
hot layers 0-19: main card 35, RAM 349 a layer; layers 20-39: main card 35, second card 102, RAM 189, file 58 (BASALT_TIER_HOT_LAYERS=20)
```

If the switch cannot be applied it logs `BASALT_TIER_HOT_LAYERS=...: not applied` and runs as upstream.

### What each hunk touches

- **0001**
  - `include/basalt/core/expert_tier.hpp`: `hot_layers_`, `homes_at(layer)`, `cover_at(layer)` (a layer's RAM places).
  - `src/core/expert_tier.cpp` `open()`: reads the variable after the homes are planned and works out the later layers' RAM count; `spill()` counts each layer's own SSD experts.
  - `src/core/expert_tier_ram.cpp` `load_ram()`: a rank's place comes from `homes_at(l)`; each layer's RAM span uses `cover_at(l)`.
  - `src/core/expert_tier_lookup.cpp` `ram_bytes()`: the same count.
- **0002**
  - `expert_tier.hpp`: `peer_lo_`; `peer_for`, `peer_card_index`, `share_for`, `share_rates_for` answer "none" for a hot layer, which every caller already handles.
  - `expert_tier.cpp` `open()`: the helper card's slots are divided over the later layers only.
  - `expert_tier_lookup.cpp`: `home_card` and `move_to_peer` leave hot layers alone.
  - `include/basalt/model/peer_hooks.hpp`: `peer_set_first`, for the start line.
- **0003**
  - `src/models/deepseek41/model.cpp`, where the table's reader is opened. A missing or short file is a start error that prints the offset and byte count to copy.
- **0004**
  - `expert_tier_lookup.cpp` `fetch_impl()`: the early return applies to the later layers only.
  - `expert_tier_ram.cpp` `open_fetch_scratch()`: the scratch slots open when there are hot layers.

## The n-gram table file

Why: the engine reads the table one 4 KiB page per row, about 540,000 pages per chunk. btrfs verifies a checksum on each one, which capped this drive at 167,000 reads a second. A file without checksums gave 424,000.

1. Start the patched engine once with the variable pointing at a file that does not exist. It stops and prints what to copy:

```text
BASALT_DS41_ENGRAM_FILE=/data/nodatasum/engram.rows: needs the 110595290400 bytes at offset 121498501120 of /data/DeepSeek-V4.1-Flash.basalt
```

2. Make a folder without checksums and copy the table into it (103 GiB for this pack, about 2 minutes):

```bash
mkdir /data/nodatasum && chattr +C /data/nodatasum
tools/engram-file.py /data/DeepSeek-V4.1-Flash.basalt 121498501120 110595290400 /data/nodatasum/engram.rows
```

3. Start with both switches:

```bash
BASALT_TIER_HOT_LAYERS=20 BASALT_DS41_ENGRAM_FILE=/data/nodatasum/engram.rows \
  ./bin/basalt serve --config configs/deepseek41-iq1m-5090-4070.json
```

- `chattr +C` is btrfs-specific. On ext4 or XFS the pack's own copy has no such cap and this patch should not be needed (not measured).
- The file holds the same bytes as the pack. Deleting it and unsetting the variable returns to the pack's copy.

## Configuration

| variable | default | purpose |
| --- | --- | --- |
| `BASALT_TIER_HOT_LAYERS` | unset (off) | Number of leading layers kept off the SSD and off the helper card. 20 for DeepSeek V4.1 Flash: the layer where its prompt read stops. |
| `BASALT_DS41_ENGRAM_FILE` | unset (the pack) | Path of the n-gram table's own file. |

`configs/deepseek41-iq1m-5090-4070.json` is the config behind the measurements:

- `gpu-mode: peer`, both cards, the helper card filled (no `peer-reserve-mib`).
- `ram-reserve-mib: 3200` leaves about 8 GiB of experts on the SSD and about 10 GiB of RAM free on a 96 GB machine. Raise it if other programs need more RAM.
- `kv: fp8`, 524,288-token context, drafter and images on.

## Measured

2026-12-23, one fresh start per configuration, one request at a time unless named.

| | upstream | patched |
| --- | --- | --- |
| decode, code | 71 tok/s | 103 tok/s |
| decode, prose | 57 tok/s | 84 tok/s |
| decode, JSON | 71 tok/s | 101 tok/s |
| two chats at once | 54 + 39 tok/s | 66 + 66 tok/s |
| cold 103K-token prompt | 52.6 s | 21.1 s |
| cold 236K-token prompt | 122.7 s | 38.1 s |
| cold 502,938-token prompt | 303.0 s | 79.4 s |
| next turn inside the 503K chat | 0.8 s | 0.6 s |
| SSD read during a 103K prompt | 160 GiB | 26 GiB |
| drive's hottest sensor in that prompt | 107 C | 95 C |
| needle test at 238K tokens | 10 / 10 | 10 / 10 |
| tool-call probe | 20 / 20 | 20 / 20 |

- Upstream is the same commit at the fastest settings found for it here: the helper card holding 3.6 GiB (7.2 GiB for the 503K prompt and the two chats). Filling the helper card on upstream is faster at decode (79 tok/s on code) but slower on prompts (79 s for 103K).
- Decode figures are the mean of three answers in one start. Decode moves a few percent between starts.
- Tool-call probe, patched: 19 turns made both calls in one step, 1 took two steps.
- With the switches unset, the patched build measured the same as upstream (53.1 s for the 103K prompt, the same placement line).

Step by step, cold 103K prompt and decode on code:

| build | 103K prompt | decode, code |
| --- | --- | --- |
| upstream | 52.6 s | 71 tok/s |
| 0001, helper card at 3.6 GiB | 48.5 s | not measured |
| 0001 + 0002, helper card filled | 25.5 s | 80 tok/s |
| + 0003 | 20.5 s | not measured |
| + 0004 | 20.2 s | 94 tok/s |
| + `ram-reserve-mib 3200` (was 8192) | 21.1 s | 103 tok/s |

What is left in a 16,384-token chunk (about 2.1 s): attention 0.7 s, experts 1.0 s, 0.3 s waiting for n-gram rows.

## Limits

- Needs experts on the main card, at most one helper card, and no layer split. Otherwise the switch is not applied.
- `--gpu-plan` does not know about the new placement.
- Tested with DeepSeek V4.1 Flash only. Patches 0001, 0002 and 0004 sit in the shared expert tier, so the switch is visible to other models, but nothing else was tried.
- Quality checks run on the patched build: the needle test and the tool-call probe. No token-by-token comparison against upstream was made.

## Tried and dropped

- **32,768-token chunks:** the larger workspace leaves the 5090 14 experts a layer instead of 35, and the 103K read crashed (`staging prompt experts: an illegal memory access`). On upstream's placement it ran and lost (54.2 s against 51.9 s).
- **1,024 n-gram reads in flight instead of 256:** no change.
- **`gpu-mode: split` with the 4070:** refused at start, since Basalt builds only its helper kernels for 40-series cards.

## Porting to a newer Basalt

```bash
./apply.sh /path/to/newer/basalt
```

- `apply.sh` checks every patch on a copy first and changes nothing when one no longer fits.
- If a patch stops fitting, the places to look for are:
  - the `place_of_rank(homes_, ...)` call in `load_ram()` and every use of `cover_` there
  - `peer_for` / `share_for` in `expert_tier.hpp`
  - the line `if (!peers_.empty()) peer_set_homes(homes_.peer);` in `open()`, which the planning block sits in front of
  - `if (reads_.is_open()) return 0;` in `fetch_impl()`
  - the `engram_->open(...)` call in `deepseek41/model.cpp`

## Project structure

```text
apply.sh                    applies patches/ to a Basalt tree
patches/                    the four patches, against Basalt main @ 076ecfb59
configs/                    the measured config
tools/engram-file.py        copies the n-gram table out of a pack
tools/make_comparison_chart.py   redraws docs/comparison-*.svg
docs/                       the comparison image, light and dark
```

## License

MIT, see [LICENSE](LICENSE). The patches modify Basalt, which is MIT licensed by its author: [LICENSE.basalt](LICENSE.basalt).
