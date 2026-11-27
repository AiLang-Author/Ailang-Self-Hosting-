# Generate the checked-in deflate corpus. The runner never calls this.
# Raw streams use wbits=-15. Gzip is RFC 1952. Zlib is RFC 1950.
import gzip
import io
import sys
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent / "deflate"


class Bits:
    def __init__(self):
        self.bits = []

    def add(self, value, n):
        for i in range(n):
            self.bits.append((value >> i) & 1)

    def add_msb(self, value, n):
        for i in range(n - 1, -1, -1):
            self.bits.append((value >> i) & 1)

    def bytes(self):
        bits = list(self.bits)
        while len(bits) % 8:
            bits.append(0)
        out = bytearray()
        for i in range(0, len(bits), 8):
            v = 0
            for b in range(8):
                v |= bits[i + b] << b
            out.append(v)
        return bytes(out)


def raw_compress(data, level=9, strategy=zlib.Z_DEFAULT_STRATEGY):
    c = zlib.compressobj(level, zlib.DEFLATED, -15, 8, strategy)
    return c.compress(data) + c.flush()


def stored(data, final):
    n = len(data)
    if n > 65535:
        raise SystemExit("stored block too long")
    hdr = bytes([1 if final else 0])
    return hdr + n.to_bytes(2, "little") + (n ^ 0xFFFF).to_bytes(2, "little") + data


def gzip_wrap(deflate_bytes, plain, extra=b"", name=b"", comment=b"", fhcrc=False):
    flg = 0
    if extra:
        flg |= 4
    if name:
        flg |= 8
    if comment:
        flg |= 16
    if fhcrc:
        flg |= 2
    hdr = bytearray(b"\x1f\x8b\x08")
    hdr.append(flg)
    hdr += b"\x00\x00\x00\x00\x00\xff"
    if extra:
        hdr += len(extra).to_bytes(2, "little") + extra
    if name:
        hdr += name + b"\x00"
    if comment:
        hdr += comment + b"\x00"
    if fhcrc:
        hdr += (zlib.crc32(hdr) & 0xFFFF).to_bytes(2, "little")
    crc = zlib.crc32(plain) & 0xFFFFFFFF
    isize = len(plain) & 0xFFFFFFFF
    return bytes(hdr) + deflate_bytes + crc.to_bytes(4, "little") + isize.to_bytes(4, "little")


def must_raw(blob, plain, label):
    got = zlib.decompress(blob, -15)
    if got != plain:
        raise SystemExit(label + " raw mismatch")


def must_fail(blob, wbits, label):
    try:
        zlib.decompress(blob, wbits)
    except zlib.error:
        return
    raise SystemExit(label + " was accepted by zlib")


def main():
    OUT.mkdir(parents=True)
    for old in OUT.iterdir():
        old.unlink()

    lines = ["# mode is raw, gzip, or zlib. bad/tight lines end with the error text."]
    cases = []

    def add_ok(mode, name, src, plain):
        (OUT / (name + ".in")).write_bytes(src)
        (OUT / (name + ".out")).write_bytes(plain)
        lines.append("ok " + mode + " " + name)
        cases.append(name)

    def add_bad(mode, name, src, msg):
        (OUT / (name + ".in")).write_bytes(src)
        lines.append("bad " + mode + " " + name + " " + msg)
        cases.append(name)

    def add_tight(mode, name, src, plain):
        (OUT / (name + ".in")).write_bytes(src)
        (OUT / (name + ".out")).write_bytes(plain)
        lines.append("tight " + mode + " " + name + " output full")
        cases.append(name)

    empty = b""
    hi = b"Hi"
    hello = b"Hello"
    binary = bytes(range(256)) * 4
    rep = b"a" * 2000
    text = (
        b"The quick brown fox jumps over the lazy dog. "
        b"Pack my box with five dozen liquor jugs. " * 8
    )

    stored_empty = stored(b"", 1)
    must_raw(stored_empty, b"", "stored_empty")
    add_ok("raw", "stored_empty", stored_empty, b"")

    stored_hi = stored(hi, 1)
    must_raw(stored_hi, hi, "stored_hi")
    add_ok("raw", "stored_hi", stored_hi, hi)

    multi = stored(b"AB", 0) + stored(b"CD", 1)
    must_raw(multi, b"ABCD", "stored_multi")
    add_ok("raw", "stored_multi", multi, b"ABCD")

    b = Bits()
    b.add(1, 1)
    b.add(1, 2)
    b.add_msb(0, 7)
    fixed_empty = b.bytes()
    must_raw(fixed_empty, b"", "fixed_empty")
    add_ok("raw", "fixed_empty", fixed_empty, b"")

    b = Bits()
    b.add(1, 1)
    b.add(1, 2)
    b.add_msb(0b01110001, 8)
    b.add_msb(0, 7)
    fixed_a = b.bytes()
    must_raw(fixed_a, b"A", "fixed_a")
    add_ok("raw", "fixed_a", fixed_a, b"A")

    fixed_hi = raw_compress(hi, strategy=zlib.Z_FIXED)
    must_raw(fixed_hi, hi, "fixed_hi")
    add_ok("raw", "fixed_hi", fixed_hi, hi)

    overlap = b"a" * 64
    fixed_ov = raw_compress(overlap, strategy=zlib.Z_FIXED)
    must_raw(fixed_ov, overlap, "fixed_overlap")
    add_ok("raw", "fixed_overlap", fixed_ov, overlap)

    dyn = raw_compress(text)
    must_raw(dyn, text, "dynamic_text")
    add_ok("raw", "dynamic_text", dyn, text)

    dyn_b = raw_compress(binary)
    must_raw(dyn_b, binary, "dynamic_binary")
    add_ok("raw", "dynamic_binary", dyn_b, binary)

    dyn_r = raw_compress(rep)
    must_raw(dyn_r, rep, "dynamic_repeat")
    add_ok("raw", "dynamic_repeat", dyn_r, rep)

    b = Bits()
    b.add(1, 1)
    b.add(1, 2)
    b.add_msb(0b01110010, 8)
    b.add_msb(0, 7)
    mixed = stored(b"A", 0) + b.bytes()
    must_raw(mixed, b"AB", "mixed_blocks")
    add_ok("raw", "mixed_blocks", mixed, b"AB")

    gz_hi = gzip.compress(hi, mtime=0)
    if gzip.decompress(gz_hi) != hi:
        raise SystemExit("gzip_hi")
    add_ok("gzip", "gzip_hi", gz_hi, hi)

    gz_empty = gzip.compress(empty, mtime=0)
    if gzip.decompress(gz_empty) != b"":
        raise SystemExit("gzip_empty")
    add_ok("gzip", "gzip_empty", gz_empty, b"")

    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, filename="hi.txt", mode="wb", mtime=0) as g:
        g.write(hello)
    gz_name = buf.getvalue()
    if gzip.decompress(gz_name) != hello:
        raise SystemExit("gzip_fname")
    add_ok("gzip", "gzip_fname", gz_name, hello)

    raw_hello = raw_compress(hello)
    gz_extra = gzip_wrap(raw_hello, hello, extra=b"xy")
    if gzip.decompress(gz_extra) != hello:
        raise SystemExit("gzip_extra")
    add_ok("gzip", "gzip_extra", gz_extra, hello)

    gz_cmt = gzip_wrap(raw_hello, hello, comment=b"note")
    if gzip.decompress(gz_cmt) != hello:
        raise SystemExit("gzip_comment")
    add_ok("gzip", "gzip_comment", gz_cmt, hello)

    gz_fh = gzip_wrap(raw_hello, hello, name=b"a", fhcrc=True)
    if gzip.decompress(gz_fh) != hello:
        raise SystemExit("gzip_fhcrc")
    add_ok("gzip", "gzip_fhcrc", gz_fh, hello)

    gz_bin = gzip.compress(binary, mtime=0)
    if gzip.decompress(gz_bin) != binary:
        raise SystemExit("gzip_binary")
    add_ok("gzip", "gzip_binary", gz_bin, binary)

    z_hi = zlib.compress(hi)
    if zlib.decompress(z_hi) != hi:
        raise SystemExit("zlib_hi")
    add_ok("zlib", "zlib_hi", z_hi, hi)

    z_empty = zlib.compress(empty)
    if zlib.decompress(z_empty) != b"":
        raise SystemExit("zlib_empty")
    add_ok("zlib", "zlib_empty", z_empty, b"")

    z_bin = zlib.compress(binary)
    if zlib.decompress(z_bin) != binary:
        raise SystemExit("zlib_binary")
    add_ok("zlib", "zlib_binary", z_bin, binary)

    z_rep = zlib.compress(rep)
    if zlib.decompress(z_rep) != rep:
        raise SystemExit("zlib_repeat")
    add_ok("zlib", "zlib_repeat", z_rep, rep)

    bad_nlen = bytes([0x01, 0x00, 0x00, 0x00, 0x00])
    must_fail(bad_nlen, -15, "bad_nlen")
    add_bad("raw", "bad_nlen", bad_nlen, "bad nlen")

    trunc_stored = bytes([0x00])
    must_fail(trunc_stored, -15, "trunc_stored")
    add_bad("raw", "trunc_stored", trunc_stored, "truncated")

    trunc_fixed = bytes([0x03])
    must_fail(trunc_fixed, -15, "trunc_fixed")
    add_bad("raw", "trunc_fixed", trunc_fixed, "truncated")

    b = Bits()
    b.add(1, 1)
    b.add(1, 2)
    b.add_msb(0b0000001, 7)
    b.add_msb(0, 5)
    bad_dist = b.bytes()
    must_fail(bad_dist, -15, "bad_distance")
    add_bad("raw", "bad_distance", bad_dist, "bad distance")

    b = Bits()
    b.add(1, 1)
    b.add(1, 2)
    b.add_msb(0b11000110, 8)
    bad_len = b.bytes()
    must_fail(bad_len, -15, "bad_length")
    add_bad("raw", "bad_length", bad_len, "bad length")

    bad_btype = bytes([0x07])
    must_fail(bad_btype, -15, "bad_btype")
    add_bad("raw", "bad_btype", bad_btype, "bad btype")

    b = Bits()
    b.add(1, 1)
    b.add(2, 2)
    b.add(0, 5)
    b.add(0, 5)
    b.add(0, 4)
    b.add(1, 3)
    b.add(1, 3)
    b.add(1, 3)
    b.add(1, 3)
    bad_tree = b.bytes()
    must_fail(bad_tree, -15, "bad_tree")
    add_bad("raw", "bad_tree", bad_tree, "bad tree")

    b = Bits()
    b.add(1, 1)
    b.add(2, 2)
    b.add(0, 5)
    b.add(0, 5)
    b.add(0, 4)
    b.add(0, 3)
    b.add(0, 3)
    b.add(0, 3)
    b.add(1, 3)
    for _ in range(258):
        b.add(0, 1)
    missing = b.bytes()
    must_fail(missing, -15, "missing_eob")
    add_bad("raw", "missing_eob", missing, "missing eob")

    add_bad("raw", "empty_in", b"", "truncated")

    b = Bits()
    b.add(1, 1)
    b.add(2, 2)
    b.add(0, 5)
    b.add(0, 5)
    b.add(0, 4)
    b.add(1, 3)
    b.add(0, 3)
    b.add(0, 3)
    b.add(0, 3)
    b.add(0, 1)
    bad_rep = b.bytes()
    must_fail(bad_rep, -15, "bad_repeat")
    add_bad("raw", "bad_repeat", bad_rep, "bad repeat")

    add_tight("raw", "tight_hello", raw_compress(hello), hello)
    add_tight("raw", "tight_a", fixed_a, b"A")

    bad_crc = bytearray(gz_hi)
    bad_crc[-8] ^= 0xFF
    try:
        gzip.decompress(bytes(bad_crc))
        raise SystemExit("bad_crc was accepted")
    except (zlib.error, EOFError, gzip.BadGzipFile):
        pass
    add_bad("gzip", "bad_crc", bytes(bad_crc), "bad crc")

    bad_isize = bytearray(gz_hi)
    bad_isize[-1] ^= 0xFF
    try:
        gzip.decompress(bytes(bad_isize))
        raise SystemExit("bad_isize was accepted")
    except (zlib.error, EOFError, gzip.BadGzipFile):
        pass
    add_bad("gzip", "bad_isize", bytes(bad_isize), "bad isize")

    add_bad("gzip", "bad_magic", b"\x00" * 18, "bad header")
    add_bad("gzip", "trunc_gzip", b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\xff", "truncated")
    add_bad("gzip", "bad_flg", b"\x1f\x8b\x08\xe0" + b"\x00" * 14, "bad header")

    bad_adler = bytearray(z_hi)
    bad_adler[-1] ^= 0xFF
    must_fail(bytes(bad_adler), 15, "bad_adler")
    add_bad("zlib", "bad_adler", bytes(bad_adler), "bad adler")

    add_bad("zlib", "bad_cm", b"\x00\x00\x00\x00\x00\x00", "bad header")
    add_bad("zlib", "bad_check", b"\x78\x00\x00\x00\x00\x00", "bad header")

    cmf = 0x78
    flg = None
    for cand in range(256):
        if cand & 0x20 and ((cmf * 256 + cand) % 31) == 0:
            flg = cand
            break
    if flg is None:
        raise SystemExit("no preset flg")
    preset = bytes([cmf, flg, 0, 0, 0, 1])
    must_fail(preset, 15, "preset_dict")
    add_bad("zlib", "preset_dict", preset, "preset dict")

    add_bad("zlib", "trunc_zlib", b"\x78\x9c", "truncated")

    (OUT / "cases.txt").write_text("\n".join(lines) + "\n")
    print("wrote " + str(len(cases)) + " cases")


if __name__ == "__main__":
    main()
