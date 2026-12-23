#!/usr/bin/env python3
"""engram-file.py PACK OFFSET BYTES OUT : copies the Engram table's bytes out of a Basalt pack into OUT, padded to a
whole 4 KiB page, for BASALT_DS41_ENGRAM_FILE. OFFSET and BYTES are in the error the engine prints when the variable
names a file that does not exist. On btrfs, OUT's folder must have checksums off first: mkdir DIR; chattr +C DIR."""
import mmap, os, sys
pack, off, n, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
assert off % 4096 == 0, "the table does not start on a page"
B = 64 << 20
src = os.open(pack, os.O_RDONLY | os.O_DIRECT)
dst = os.open(out + ".part", os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_DIRECT, 0o644)
buf = mmap.mmap(-1, B)
done = 0
while done < n:
    want = min(B, n - done)
    padded = (want + 4095) // 4096 * 4096
    got = os.preadv(src, [memoryview(buf)[:padded]], off + done)
    assert got >= want, "short read"
    if padded > want: buf[want:padded] = bytes(padded - want)
    os.pwritev(dst, [memoryview(buf)[:padded]], done)
    done += want
os.fsync(dst); os.close(dst); os.close(src)
os.rename(out + ".part", out)
print(f"{out}: {os.path.getsize(out)} bytes")
