# Generate the checked-in WebSocket corpus. The runner never calls this.
import hashlib
import base64
from pathlib import Path

OUT = Path(__file__).resolve().parent / "ws"
GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def frame(fin, opcode, payload, mask=None, rsv=0, form=None):
    n = len(payload)
    if form is None:
        if n < 126:
            form = n
        elif n < 65536:
            form = 126
        else:
            form = 127
    b0 = ((fin & 1) << 7) | ((rsv & 7) << 4) | (opcode & 15)
    b1 = form & 127
    out = bytearray([b0, b1])
    if form == 126:
        out += n.to_bytes(2, "big")
    elif form == 127:
        out += n.to_bytes(8, "big")
    if mask is not None:
        out[1] |= 0x80
        out += mask
        out += bytes(payload[i] ^ mask[i % 4] for i in range(n))
    else:
        out += payload
    return bytes(out)


def main():
    OUT.mkdir(parents=True)
    for old in OUT.iterdir():
        old.unlink()
    lines = ["# WebSocket RFC 6455 frames. bad lines end with the error text."]

    def put(name, blob):
        (OUT / (name + ".in")).write_bytes(blob)

    def put_out(name, blob):
        (OUT / (name + ".out")).write_bytes(blob)

    def sha(name, data):
        put(name, data)
        put_out(name, hashlib.sha1(data).digest())
        lines.append("sha1 " + name)

    sha("sha_empty", b"")
    sha("sha_abc", b"abc")
    sha("sha_55", b"a" * 55)
    sha("sha_56", b"a" * 56)
    sha("sha_64", b"a" * 64)

    key = b"dGhlIHNhbXBsZSBub25jZQ=="
    acc = base64.b64encode(hashlib.sha1(key + GUID).digest())
    put("accept_rfc", key)
    put_out("accept_rfc", acc)
    lines.append("accept accept_rfc")

    def add_frame(name, blob, payload, fin, opcode):
        put(name, blob)
        put_out(name, payload)
        lines.append("frame " + name + " " + str(fin) + " " + str(opcode))

    hello = b"Hello"
    add_frame("text_hello", frame(1, 1, hello), hello, 1, 1)
    add_frame("text_empty", frame(1, 1, b""), b"", 1, 1)
    add_frame("bin_hi", frame(1, 2, b"\x00\x01\xff"), b"\x00\x01\xff", 1, 2)
    mask = b"\x01\x02\x03\x04"
    add_frame("masked_hello", frame(1, 1, hello, mask), hello, 1, 1)
    block = b"A" * 126
    add_frame("len16", frame(1, 2, block), block, 1, 2)
    big = b"B" * 65536
    add_frame("len64", frame(1, 2, big), big, 1, 2)
    add_frame("ping_xy", frame(1, 9, b"xy"), b"xy", 1, 9)
    add_frame("pong_empty", frame(1, 10, b""), b"", 1, 10)
    add_frame("close_empty", frame(1, 8, b""), b"", 1, 8)
    add_frame("close_1000", frame(1, 8, b"\x03\xe8bye"), b"\x03\xe8bye", 1, 8)

    def add_bad(name, blob, msg):
        put(name, blob)
        lines.append("badframe " + name + " " + msg)

    add_bad("bad_rsv", frame(1, 1, b"", rsv=1), "bad rsv")
    add_bad("bad_opcode", frame(1, 3, b""), "bad opcode")
    add_bad("bad_opcode_b", bytes([0x8B, 0x00]), "bad opcode")
    add_bad("trunc_hdr", bytes([0x81]), "truncated")
    add_bad("trunc_pay", bytes([0x81, 0x05, 0x41]), "truncated")
    add_bad("trunc_mask", bytes([0x81, 0x81, 0x01, 0x02]), "truncated")
    add_bad("nonmin16", frame(1, 1, b"A", form=126), "bad length")
    add_bad("nonmin64", frame(1, 1, b"A", form=127), "bad length")
    add_bad("len_high", bytes([0x82, 0x7F, 0x80, 0, 0, 0, 0, 0, 0, 0]), "bad length")
    add_bad("close_one", frame(1, 8, b"\x00"), "bad close")
    add_bad("close_1005", frame(1, 8, b"\x03\xed"), "bad close")
    add_bad("close_1004", frame(1, 8, b"\x03\xec"), "bad close")
    add_bad("close_999", frame(1, 8, (999).to_bytes(2, "big")), "bad close")
    add_bad("frag_ping", frame(0, 9, b""), "bad control")
    add_bad("ping_long", frame(1, 9, b"Z" * 200), "bad control")
    add_bad("close_utf8", frame(1, 8, b"\x03\xe8\xff"), "bad utf8")

    def add_feed(name, blob, exp, pending):
        put(name, blob)
        (OUT / (name + ".exp")).write_bytes(exp)
        lines.append("feed " + name + " " + str(pending))

    def add_badfeed(name, blob, msg):
        put(name, blob)
        lines.append("badfeed " + name + " " + msg)

    add_feed("feed_hello", frame(1, 1, hello), b"text Hello\n", 0)
    two = frame(1, 1, hello) + frame(1, 2, b"Z")
    add_feed("feed_two", two, b"text Hello\nbin 5a\n", 0)
    frag = frame(0, 1, b"Hel") + frame(1, 0, b"lo")
    add_feed("feed_frag", frag, b"text Hello\n", 0)
    cafe = frame(0, 1, b"caf\xc3") + frame(1, 0, b"\xa9")
    add_feed("feed_cafe", cafe, "text café\n".encode(), 0)
    mid = frame(0, 1, b"Hel") + frame(1, 9, b"") + frame(1, 0, b"lo")
    add_feed("feed_ping_mid", mid, b"ping\ntext Hello\n", 0)
    add_feed("feed_partial", bytes([0x81, 0x05, 0x41]), b"", 3)
    both = frame(1, 1, hello) + bytes([0x81])
    add_feed("feed_extra", both, b"text Hello\n", 1)
    masked_frag = frame(0, 1, b"AB", mask) + frame(1, 0, b"CD", mask)
    add_feed("feed_masked_frag", masked_frag, b"text ABCD\n", 0)
    add_feed("feed_close", frame(1, 8, b"\x03\xe8bye"), b"close 1000 bye\n", 0)
    add_feed("feed_close_empty", frame(1, 8, b""), b"close -\n", 0)

    add_badfeed("lone_cont", frame(1, 0, b"A"), "bad fragment")
    add_badfeed("nested", frame(0, 1, b"A") + frame(1, 1, b"B"), "bad fragment")
    add_badfeed("feed_utf8", frame(1, 1, b"\xff"), "bad utf8")
    add_badfeed("feed_rsv", frame(1, 1, b"", rsv=1), "bad rsv")

    def add_round(name, payload, fin, opcode, mask_key):
        blob = frame(fin, opcode, payload, mask_key)
        put(name, blob)
        put_out(name, payload)
        m = 0 if mask_key is None else 1
        lines.append("round " + name + " " + str(fin) + " " + str(opcode) + " " + str(m))

    add_round("round_hello", hello, 1, 1, None)
    add_round("round_mask", hello, 1, 1, mask)
    add_round("round_16", b"C" * 200, 1, 2, None)
    add_round("round_64", big, 1, 2, None)
    add_round("round_empty", b"", 1, 1, None)

    lines.append("call ping ping_xy")
    lines.append("call pong pong_empty")
    put("close_call", frame(1, 8, b"\x03\xe8bye"))
    put_out("close_call", b"bye")
    lines.append("call close close_call 1000")
    (OUT / "close_empty_call.in").write_bytes(frame(1, 8, b""))
    lines.append("call close close_empty_call 0")
    lines.append("badclose 1005")
    lines.append("badclose 999")

    (OUT / "cases.txt").write_text("\n".join(lines) + "\n")
    print("wrote", len(lines) - 1, "lines")


if __name__ == "__main__":
    main()
