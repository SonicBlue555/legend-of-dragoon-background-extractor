"""Self-check for extract_backgrounds on synthetic submap data (no game data needed)."""
import os
import struct
import tempfile
import zlib

import extract_backgrounds as eb
import lodlib


def make_tim(org_x, w_words, h, pal, pixels):
    assert len(pal) == 256 and len(pixels) == w_words * 2 * h
    clut = b"".join(struct.pack("<H", c) for c in pal)
    return (struct.pack("<II", 0x10, 0x9)                       # magic, 8bpp + CLUT
            + struct.pack("<IHHHH", 12 + len(clut), 768, 496, 1, 1) + clut
            + struct.pack("<IHHHH", 12 + len(pixels), org_x, 0, w_words, h) + pixels)


def make_env(tiles, nbg, nfg):
    out = bytearray(0x18 + len(tiles) * 0x24)
    struct.pack_into("<HhBBB", out, 0x10, 300, 0, len(tiles), nbg, nfg)
    for i, t in enumerate(tiles):
        at = 0x18 + i * 0x24
        struct.pack_into("<h", out, at + 6, t["type"])
        struct.pack_into("<4h", out, at + 8, *t["vram"])
        struct.pack_into("<2h", out, at + 0x10, *t["offset"])
        struct.pack_into("<Hh", out, at + 0x20, t["tpage"], t["clut"])
    return bytes(out)


def read_png(path):
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, w, h, ctype = 8, b"", None, None, None
    while pos < len(data):
        n = struct.unpack_from(">I", data, pos)[0]
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if tag == b"IHDR":
            w, h, depth, ctype = struct.unpack_from(">IIBB", body, 0)
            assert depth == 8 and ctype == 2, (depth, ctype)  # opaque RGB
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
    raw = zlib.decompress(idat)
    stride = w * 3 + 1
    rows = []
    for y in range(h):
        line = raw[y * stride:(y + 1) * stride]
        assert line[0] == 0
        rows.append(line[1:])
    return w, h, rows


def px(rows, x, y):
    r = rows[y]
    return tuple(r[x * 3:x * 3 + 3])


def build_synthetic():
    pal = [0] * 256
    pal[1], pal[2], pal[3] = 0x001F, 0x03E0, 0x7C00  # red, green, blue
    # TIM 0 (128x64, tpage 0x86): all red
    t0 = make_tim(384, 64, 64, pal, bytes([1]) * (128 * 64))
    # TIM 1 (128x64, tpage 0x87): green with a transparent hole at local (16..31, 16..31)
    p1 = bytearray([2]) * (128 * 64)
    for y in range(16, 32):
        for x in range(16, 32):
            p1[y * 128 + x] = 0
    t1 = make_tim(448, 64, 64, pal, bytes(p1))
    # TIM 2 (32x64, tpage 0x88): cutout, blue in local (16..31, 16..31), transparent elsewhere
    p2 = bytearray([0]) * (32 * 64)
    for y in range(16, 32):
        for x in range(16, 32):
            p2[y * 32 + x] = 3
    t2 = make_tim(512, 16, 64, pal, bytes(p2))
    bg0 = {"type": 0x4E, "vram": (0, 0, 128, 64), "offset": (0, 0), "tpage": 0x86, "clut": 496}
    bg1 = {"type": 0x4E, "vram": (0, 0, 128, 64), "offset": (128, 0), "tpage": 0x87, "clut": 497}
    fg = {"type": 0x00, "vram": (0, 0, 32, 64), "offset": (128, 0), "tpage": 0x88, "clut": 498}
    cut0 = {"env": lodlib.parse_env(make_env([bg0, bg1, fg], 2, 1)),
            "tims": [lodlib.Tim(t0), lodlib.Tim(t1), lodlib.Tim(t2)]}
    cut2 = {"env": lodlib.parse_env(make_env([bg0], 1, 0)), "tims": [lodlib.Tim(t0)]}
    return {0: cut0, 2: cut2}


class FakeDisc:
    raw = 0
    closed = False
    data = build_synthetic()

    def cuts(self):
        return [0, 1, 2]

    def load_cut(self, cut):
        return self.data.get(cut)

    def close(self):
        FakeDisc.closed = True


def main():
    # PNG writer round trip
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "t.png")
        eb.write_png(p, 2, 2, bytes([10, 20, 30, 40, 50, 60, 70, 255,
                                      80, 90, 100, 0, 110, 120, 130, 255]))
        w, h, rows = read_png(p)
        assert (w, h) == (2, 2) and px(rows, 0, 0) == (10, 20, 30) and px(rows, 1, 1) == (110, 120, 130)

    orig_find, orig_disc = eb.lodlib.find_discs, eb.lodlib.Disc
    eb.lodlib.find_discs = lambda source: [{"path": str(source), "raw": 0, "label": "Disc 1"}]
    eb.lodlib.Disc = lambda path: FakeDisc()
    try:
        with tempfile.TemporaryDirectory() as out:
            ok, skipped, log_path = eb.extract("fake", out, quiet=True)
            assert (ok, skipped) == (2, 1), (ok, skipped)
            assert os.path.isfile(os.path.join(out, "Disc 1", "cut_000.png"))
            assert os.path.isfile(os.path.join(out, "Disc 1", "cut_002.png"))
            assert not os.path.exists(os.path.join(out, "Disc 1", "cut_001.png"))
            log = open(log_path, encoding="utf-8").read()
            assert "Disc 1 cut 001 skipped" in log and "extracted 2 backgrounds (1 skipped)" in log, log
            w, h, rows = read_png(os.path.join(out, "Disc 1", "cut_000.png"))
            assert (w, h) == (256, 64), (w, h)
            assert px(rows, 0, 0) == (248, 0, 0), px(rows, 0, 0)       # red bg tile 0
            assert px(rows, 140, 10) == (0, 248, 0), px(rows, 140, 10)  # green bg tile 1
            assert px(rows, 150, 20) == (0, 0, 248), px(rows, 150, 20)  # cutout fills hole
            w, h, rows = read_png(os.path.join(out, "Disc 1", "cut_002.png"))
            assert (w, h) == (128, 64) and px(rows, 5, 5) == (248, 0, 0)
            assert FakeDisc.closed

        with tempfile.TemporaryDirectory() as out:
            ok, skipped, log_path = eb.extract("fake", out, only={0}, foregrounds=False, quiet=True)
            assert (ok, skipped) == (1, 0), (ok, skipped)
            assert os.listdir(os.path.join(out, "Disc 1")) == ["cut_000.png"]
            w, h, rows = read_png(os.path.join(out, "Disc 1", "cut_000.png"))
            assert px(rows, 150, 20) == (0, 0, 0), px(rows, 150, 20)    # hole left uncovered
            assert px(rows, 140, 10) == (0, 248, 0), px(rows, 140, 10)

        eb.lodlib.find_discs = lambda source: []
        try:
            eb.extract("fake", "unused")
            raise AssertionError("missing discs accepted")
        except ValueError:
            pass
    finally:
        eb.lodlib.find_discs, eb.lodlib.Disc = orig_find, orig_disc
    print("test_extract OK")


if __name__ == "__main__":
    main()
