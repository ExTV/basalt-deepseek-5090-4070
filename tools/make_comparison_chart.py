#!/usr/bin/env python3
"""Draws docs/comparison-light.svg and docs/comparison-dark.svg: Basalt with the patches (the current set and the
2026-12-26 set) against Basalt as it ships, on the same PC. The numbers are in DATA and CHECKS below and in the
README; change them in both places, then run this again.

    tools/make_comparison_chart.py
"""
import os
# (title, unit note, now, 2026-12-26, upstream, value format, higher is better)
DATA = [
    ("Decode speed, code", "tokens per second, mean of 3 answers", 158, 135, 71, "{:.0f}", True),
    ("Decode speed, prose", "tokens per second, mean of 3 answers", 108, 101, 57, "{:.0f}", True),
    ("Decode speed, JSON", "tokens per second, mean of 3 answers", 148, 136, 71, "{:.0f}", True),
    ("103K-token prompt", "seconds to read", 19.7, 19.5, 52.6, "{:.1f} s", False),
    ("236K-token prompt", "seconds to read", 39.0, 39.4, 122.7, "{:.1f} s", False),
    ("Decode inside a 103K chat", "tokens per second, one answer", 129, 105, 61, "{:.0f}", True),
]
# (title, unit note, now, 2026-12-26, upstream, format, higher is better, the line under the bars)
CHECKS = [
    ("Next turn in a 103K chat", "seconds until the first token", 0.4, 0.5, 1.1, "{:.1f} s", False, "2.8x sooner"),
    ("Needle test", "codes found in a 238K-token prompt, of 10", 10, 10, 10, "{:.0f} / 10", True, "unchanged"),
    ("Tool-call probe", "turns with both calls made, of 20", 20, 20, 20, "{:.0f} / 20", True, "now: 14 in one step, 6 over two"),
]
THEMES = {
    "light": dict(bg="#fcfcfb", ink="#0b0b0b", ink2="#52514e", muted="#898781", base="#c3c2b7", ours="#2a78d6", mid="#93bdf0", theirs="#eb6834"),
    "dark": dict(bg="#1a1a19", ink="#f0efec", ink2="#c3c2b7", muted="#898781", base="#383835", ours="#3987e5", mid="#1f4f8f", theirs="#d95926"),
}
W, COLS, PW, PH, X0, Y0, GX, GY = 1000, 3, 300, 172, 30, 156, 20, 22
LABEL_W, BAR_MAX, BAR_H = 66, 150, 14
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

def bar(x, y, w, color):
    r = min(4, w / 2)   # square at the baseline, rounded at the data end
    return (f'<path d="M{x},{y} h{w - r:.1f} a{r},{r} 0 0 1 {r},{r} v{BAR_H - 2 * r} a{r},{r} 0 0 1 -{r},{r} h-{w - r:.1f} z" '
            f'fill="{color}"/>')

def panel(t, px, py, title, note, higher, ours, mid, theirs, fmt, caption):
    o = [f'<text x="{px}" y="{py + 18}" font-size="15" font-weight="600" fill="{t["ink"]}">{title}</text>',
         f'<text x="{px}" y="{py + 36}" font-size="12" fill="{t["muted"]}">{note}, {"higher" if higher else "lower"} is better</text>']
    top = max(ours, mid, theirs); bx = px + LABEL_W
    o.append(f'<line x1="{bx}" y1="{py + 50}" x2="{bx}" y2="{py + 130}" stroke="{t["base"]}" stroke-width="1"/>')
    for j, (name, v, color) in enumerate((("Now", ours, t["ours"]), ("Dec 26", mid, t["mid"]), ("Upstream", theirs, t["theirs"]))):
        y = py + 56 + j * 24; w = max(3, BAR_MAX * v / top)
        o += [f'<text x="{px}" y="{y + 11.5}" font-size="12" fill="{t["ink2"]}">{name}</text>', bar(bx, y, w, color),
              f'<text x="{bx + w + 7:.1f}" y="{y + 11.5}" font-size="13" font-weight="600" fill="{t["ink"]}">{fmt.format(v)}</text>']
    o.append(f'<text x="{bx}" y="{py + 152}" font-size="12.5" fill="{t["ink2"]}">{caption}</text>')
    return o

def draw(t):
    rows = (len(DATA) + COLS - 1) // COLS
    QY = Y0 + rows * PH + (rows - 1) * GY + 30
    H = QY + 44 + PH + 98
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" role="img" '
         f'aria-label="Basalt with the patches, now and on 2026-12-26, against Basalt as it ships, DeepSeek V4.1 Flash on one PC: six speed measurements and three checks">',
         f'<rect width="{W}" height="{H}" rx="10" fill="{t["bg"]}"/>',
         f'<text x="{X0}" y="42" font-size="22" font-weight="600" fill="{t["ink"]}">Same PC: Basalt with the patches against Basalt as it ships</text>',
         f'<text x="{X0}" y="66" font-size="13.5" fill="{t["ink2"]}">RTX 5090 + RTX 4070 Ti SUPER (PCIe 3.0 x1), 96 GB of RAM. DeepSeek V4.1 Flash 1214 (763B) at 1 bit, 524,288-token context.</text>',
         *[x for k, (c, txt) in enumerate(((t["ours"], "Now: Basalt main 2fefceb0d + patches 0001-0022, Unsloth UD-IQ1_S pack, measured 2026-12-28"),
                                           (t["mid"], "Dec 26: the same base + patches 0001-0014, GSQ-RCO IQ1_M pack"),
                                           (t["theirs"], "Upstream: Basalt main 076ecfb59 at its fastest settings here, GSQ-RCO IQ1_M pack")))
           for x in (f'<rect x="{X0}" y="{82 + 19 * k}" width="12" height="12" rx="2" fill="{c}"/>',
                     f'<text x="{X0 + 18}" y="{93 + 19 * k}" font-size="13" fill="{t["ink"]}">{txt}</text>')]]
    for i, (title, note, ours, mid, theirs, fmt, higher) in enumerate(DATA):
        ratio = ours / theirs if higher else theirs / ours
        o += panel(t, X0 + (i % COLS) * (PW + GX), Y0 + (i // COLS) * (PH + GY), title, note, higher, ours, mid, theirs, fmt,
                   f"{ratio:.1f}x faster than upstream")
    o += [f'<line x1="{X0}" y1="{QY - 22}" x2="{W - X0}" y2="{QY - 22}" stroke="{t["base"]}" stroke-width="1"/>',
          f'<text x="{X0}" y="{QY + 6}" font-size="17" font-weight="600" fill="{t["ink"]}">Long chats and answers</text>']
    for i, (title, note, ours, mid, theirs, fmt, higher, caption) in enumerate(CHECKS):
        o += panel(t, X0 + i * (PW + GX), QY + 22, title, note, higher, ours, mid, theirs, fmt, caption)
    fy = H - 82
    notes = ["Same test script, one fresh start each, default thinking, one request at a time, learned expert profile on for both patched bars.",
             "Now: no expert on the SSD, 4070 filled. Dec 26: 8 GiB of experts on the SSD. Upstream: 4070 holding 3.6 GiB, 13 GiB of experts on the SSD;",
             "later upstream commits tied it on decode and unmodified 2fefceb0d stops on long prompts here.",
             "The two packs hold the same amount of routed experts (115.2 and 114.9 GB). Upstream was not measured on UD-IQ1_S; on one engine that pack",
             "decoded code as fast as IQ1_M and prose and JSON about 10% slower, so the change of pack does not flatter the newest bars."]
    o += [f'<text x="{X0}" y="{fy + 16 * k}" font-size="11.5" fill="{t["muted"]}">{n}</text>' for k, n in enumerate(notes)]
    o.append('</svg>')
    return "\n".join(o) + "\n"

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
for name, t in THEMES.items():
    open(os.path.join(out, f"comparison-{name}.svg"), "w").write(draw(t))
    print("wrote docs/comparison-%s.svg" % name)
