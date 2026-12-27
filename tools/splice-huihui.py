#!/usr/bin/env python3
"""Put huihui-ai's abliterated dense tensors into a Basalt pack made from Unsloth's DeepSeek V4.1 Flash 1214 GGUFs.

    BASALT_TOOLS=/path/to/basalt/tools tools/splice-huihui.py STOCK.basalt OUT.basalt PATCH_DIR [START END]

OUT is a copy of STOCK (a reflink where the file system has them) whose attn_output_b and ffn_down_shexp tensors of
layers START..END (default 8..28, the range of huihui-ai's own release) are replaced inside the pack's `gguf` section.
PATCH_DIR is `patch-unsloth/patch-unsloth-Q8` of huihui-ai/Huihui-DeepSeek-V4.1-Flash-1214-abliterated-GGUF: one patch
GGUF and its .key. The patch stores every tensor once per quant type, XOR-ed with the key and named NAME_<ggml type>;
only the tensor of the stock tensor's own type and byte size is taken, so no offset in the pack moves. The section's
SHA-256 in the pack header is rewritten. Routed experts, the n-gram table, the drafter and the image encoder are not
touched. It does to the pack what their patch-unsloth-...-dec.py does to the GGUF shards. Needs numpy.
"""
import glob, hashlib, json, os, pathlib, re, subprocess, sys

import numpy as np

sys.path.insert(0, os.environ.get("BASALT_TOOLS", "tools"))
import gguf_reader as gr  # noqa: E402
import model_file as mf  # noqa: E402


def set_digest(f, name, digest):
    """Rewrite one section's SHA-256 in the header of a single-file pack."""
    head = f.seek(0) or f.read(mf.HEADER_BYTES)
    magic, ver, nsec, fbytes, part, extra, _, pid = mf.HEADER.unpack_from(head, 0)
    table, hit = [], 0
    for k in range(nsec):
        rn, off, size, dig, pt, _ = mf.ENTRY.unpack_from(head, mf.HEADER.size + k * mf.ENTRY.size)
        nm = rn.rstrip(b"\0").decode()
        hit += nm == name
        table.append((nm, pt, off, size, digest if nm == name else dig))
    if hit != 1 or extra != 0 or pid != b"\0" * 32:
        sys.exit("a pack in parts or with a pack id is not handled")
    f.seek(0)
    f.write(mf.build_header(part, extra, pid, fbytes, table, version=ver))
    f.flush()
    os.fsync(f.fileno())


def main():
    if len(sys.argv) not in (4, 6):
        sys.exit(__doc__)
    stock, out, pdir = sys.argv[1:4]
    lo, hi = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) == 6 else (8, 28)
    pg, kf = glob.glob(os.path.join(pdir, "*.gguf")), glob.glob(os.path.join(pdir, "*.key"))
    if len(pg) != 1 or len(kf) != 1:
        sys.exit(f"{pdir}: expected one patch .gguf and one .key")
    key = np.frombuffer(open(kf[0], encoding="utf-8").read().strip().encode(), dtype=np.uint8)
    patch = gr.GGUFFile(pathlib.Path(pg[0]))
    by_name = {t.name: t for t in patch.tensors}
    type_id = {v: k for k, v in gr.GGML_TYPES.items()}
    m = mf.ModelFile(stock)
    goff, gsize = m.section("gguf")
    meta = json.loads(m.read("meta"))["tensors"]
    todo = []
    for n, e in meta.items():
        mm = re.match(r"blk\.(\d+)\.(attn_output_b|ffn_down_shexp)\.weight$", n)
        if mm and lo <= int(mm[1]) <= hi:
            t = by_name.get(f"{n}_{type_id[e['type']]}")
            if t is None or t.type_name != e["type"] or t.expected_bytes() != e["bytes"]:
                sys.exit(f"{n}: the patch has no {e['type']} tensor of {e['bytes']} bytes")
            todo.append((n, e, t))
    if len(todo) != 2 * (hi - lo + 1):
        sys.exit(f"found {len(todo)} tensors to replace, expected {2 * (hi - lo + 1)}")
    if os.path.exists(out):
        sys.exit(f"{out} exists")
    subprocess.run(["cp", "--reflink=auto", stock, out], check=True)
    with open(out, "r+b") as f, open(pg[0], "rb") as g:
        for n, e, t in todo:
            g.seek(patch.data_start + t.offset)
            b = np.frombuffer(g.read(e["bytes"]), dtype=np.uint8).copy()
            if b.size != e["bytes"]:
                sys.exit(f"{n}: short read from the patch")
            b ^= np.resize(key, b.size)
            f.seek(goff + e["offset"])
            if f.read(e["bytes"]) == b.tobytes():
                sys.exit(f"{n}: the pack already holds the patched tensor")
            f.seek(goff + e["offset"])
            f.write(b.tobytes())
            print(f"{n} {e['type']} {e['bytes']} bytes")
        f.flush()
        os.fsync(f.fileno())
        h = hashlib.sha256()
        f.seek(goff)
        left = gsize
        while left:
            c = f.read(min(left, 64 << 20))
            h.update(c)
            left -= len(c)
        set_digest(f, "gguf", h.digest())
    m2 = mf.ModelFile(out)
    print(f"replaced {len(todo)} tensors; gguf section verifies: {m2.verify('gguf')}, meta verifies: {m2.verify('meta')}")


if __name__ == "__main__":
    main()
