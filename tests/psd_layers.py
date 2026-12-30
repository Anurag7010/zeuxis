"""Layer records of a PSD, read from its own bytes: (blend mode, name). For checking that a handoff is really layered."""
import struct


def records(path):
    f = open(path, "rb"); assert f.read(4) == b"8BPS"; f.seek(26)
    for _ in range(2): f.seek(struct.unpack(">I", f.read(4))[0], 1)
    f.read(4); n = struct.unpack(">I", f.read(4))[0]
    if n == 0:                                                    # 16-bit files keep their layers in a block of their own
        m = struct.unpack(">I", f.read(4))[0]; f.seek(m, 1); t = f.read(64); i = t.index(b"8BIMLr16"); f.seek(i + 12 - 64, 1)
    n = abs(struct.unpack(">h", f.read(2))[0]); out = []
    for _ in range(n):
        f.read(16); c = struct.unpack(">H", f.read(2))[0]; f.seek(6 * c, 1); assert f.read(4) == b"8BIM"; mode = f.read(4).decode(); f.read(4); x = struct.unpack(">I", f.read(4))[0]; end = f.tell() + x
        for _ in range(2): f.seek(struct.unpack(">I", f.read(4))[0], 1)
        out.append((mode, f.read(f.read(1)[0]).decode("latin1"))); f.seek(end)
    return out
