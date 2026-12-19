"""Run with the watch relay's audio.py. Only synthetic input and numeric output."""
import math
import struct
from audio import encoder, decode


def probe():
    pcm = b''.join(struct.pack('<h', round(6000 * math.sin(2 * math.pi *
        (180 * i / 24000 + 45 * (i / 24000) ** 2)))) for i in range(48000))
    with encoder(10) as encode:
        wire = encode(pcm)
    assert len(decode(wire)) == len(pcm)
    pos = matches = count = 0
    while pos < len(wire):
        length, _ = struct.unpack_from('>II', wire, pos)
        pos += 8
        packet = wire[pos:pos + length]
        assert len(packet) == length
        # Current mgcommands.h capture profile. Necessary conditions only.
        matches += length == 40 and packet[0] == 0xB8
        count += 1
        pos += length
    assert count == 100 and pos == len(wire)
    print(f'{count} synthetic 20ms packets, {len(wire)} bytes with Zepp framing, '
          f'{len(wire)-8*count} raw bytes, {matches} match Muse capture size and TOC')


if __name__ == '__main__':
    probe()
