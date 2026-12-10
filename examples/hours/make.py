#!/usr/bin/env python3
"""Draw the box style.css shows when hovering over an hour of dayline: frame.png, next to this file.

It's 26x60, for a 13x30 slice on a 2x screen. The picture is a rolling window, so a slice is a different
hour every hour and the box can't name it; the hover text does. Only needed to change how it looks: the
image is in git. No extra packages needed. write() and GLYPHS are kept for a box with text in it.
"""
import pathlib
import struct
import zlib

W, H, DOT, EDGE = 26, 60, 2, 2   # a letter's pixel is 2x2 real ones; so is the border's width
BG, TEXT, GOLD = (0x28, 0x28, 0x28), (0xfb, 0xf1, 0xc7), (0xd8, 0xa6, 0x57)
GLYPHS = {
    "0": ".##. #..# #..# #..# #..# #..# .##.", "1": "..#. .##. ..#. ..#. ..#. ..#. .###",
    "2": ".##. #..# ...# ..#. .#.. #... ####", "3": "###. ...# ...# .##. ...# ...# ###.",
    "4": "#..# #..# #..# #### ...# ...# ...#", "5": "#### #... ###. ...# ...# #..# .##.",
    "6": ".##. #... #... ###. #..# #..# .##.", "7": "#### ...# ...# ..#. ..#. .#.. .#..",
    "8": ".##. #..# #..# .##. #..# #..# .##.", "9": ".##. #..# #..# .### ...# ...# .##.",
    "A": ".#. #.# #.# ### #.# #.# #.#", "P": "##. #.# #.# ##. #.. #.. #..",
    "M": "#...# ##.## #.#.# #.#.# #...# #...# #...#"}
GLYPHS = {k: v.split() for k, v in GLYPHS.items()}


def write(rows, text, y, colour):
    x = (W - DOT * (sum(len(GLYPHS[c][0]) + 1 for c in text) - 1)) // 2
    for c in text:
        for j, line in enumerate(GLYPHS[c]):
            for i, dot in enumerate(line):
                if dot == "#":
                    for yy in range(y + DOT * j, y + DOT * (j + 1)):
                        for xx in range(x + DOT * i, x + DOT * (i + 1)):
                            rows[yy][xx] = colour
        x += DOT * (len(GLYPHS[c][0]) + 1)


def png(rows):
    def part(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    raw = b"".join(b"\0" + bytes(v for px in row for v in px) for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))


rows = [[BG if EDGE <= x < W - EDGE and EDGE <= y < H - EDGE else GOLD for x in range(W)] for y in range(H)]
(pathlib.Path(__file__).resolve().parent / "frame.png").write_bytes(png(rows))
