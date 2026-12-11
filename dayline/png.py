"""A tiny PNG writer (8-bit RGB, or RGBA when the pixels carry an alpha)."""
import struct
import zlib


def encode(rows):
    """rows: equal-length lists of (r, g, b) or (r, g, b, a)."""
    h, w, n = len(rows), len(rows[0]), len(rows[0][0])
    raw = b"".join(b"\0" + bytes(v for px in row for v in px) for row in rows)

    def part(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    colour = 6 if n == 4 else 2
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, colour, 0, 0, 0))
            + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))
