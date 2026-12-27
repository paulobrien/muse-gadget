"""Exercise the OTA manifest parser used on both microcontrollers."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PARTITIONS = "4294c3a9a4ee2882eeb99ef3a01bed674130eb8fdacac390ef4c5e4576a3afe7"


class Manifest(unittest.TestCase):
    def test_policy(self):
        for board in ("waveshare_s3_18", "waveshare_s3_175c"):
            with self.subTest(board=board), tempfile.TemporaryDirectory() as d:
                src = Path(d)/"check.c"
                src.write_text(r'''
#include "community_manifest.h"
#include <stdio.h>
int main(void) {
    community_manifest_t m;
    bool newer = false;
    if (fread(&m, 1, sizeof(m), stdin) != sizeof(m) || getchar() != EOF ||
        !community_policy(&m, "1.1.0+g12345678", &newer)) return 2;
    return newer ? 0 : 1;
}
''')
                exe = Path(d)/"check"
                subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                "-I", ROOT/"sdk/esp32/main", f'-DCONFIG_MUSE_BOARD_ID="{board}"',
                                src, "-o", exe], check=True)

                def packet(version=b"1.1.1+g12345678", size=4096):
                    prefix = f"muse-ota-v1|preview|wifi-conversation|{board}|{PARTITIONS}|"
                    return prefix.encode()+struct.pack("<32sI32s64s", version, size, bytes(32), bytes(64))

                def check(data, code):
                    self.assertEqual(subprocess.run([exe], input=data, timeout=5).returncode, code)
                check(packet(), 0)
                check(packet(b"1.10.0+g12345678", 4194304), 0)
                check(packet(b"1.1.0+g12345678"), 1)
                for version in (b"1.0.9+gffffffff", b"1.1.0+gffffffff", b"1.1.01+g12345678",
                                b"2.1.0+g12345678\0X", b"1.1.1", b"x"*32, b"1.1.1000+g12345678"):
                    check(packet(version), 2)
                for size in (0, 4095, 4194305, 4198400, 0xffffffff):
                    check(packet(size=size), 2)
                for tag in (b"preview", b"wifi-conversation", board.encode(), PARTITIONS.encode()):
                    check(packet().replace(tag, b"x"*len(tag)), 2)
                check(packet()+b"x", 2)
                check(packet()[:-1], 2)
