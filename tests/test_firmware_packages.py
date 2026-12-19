"""Synthetic ESP image checks. Never read device settings or open USB."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import package_firmware as fw


def image(board, app):
    data = bytearray(256)
    data[0] = 0xE9
    data[3] = 0x5F if board == "s3-175c" else 0x4F
    data[12] = 9
    data[23] = 1
    if app:
        data[48:63] = b"1.0.0+g01234567"
        data[80:92] = b"muse-gadget\0"
        data.extend(f"muse-gadget-waveshare-{board}\0waveshare_{board.replace('-', '_')}\0".encode())
    data.extend(hashlib.sha256(data).digest())
    if app:
        data.extend(b"\xe7\x02" + bytes(4094))
    return bytes(data)


class Packages(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.build = Path(workspace.name)
        table = b"test table"
        for name, data in (("partition_table/partition-table.bin", table),
                           ("ota_data_initial.bin", b"\xff" * 8192), ("private.bin", b"excluded")):
            p = self.build / name
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(data)
        table_patch = patch.object(fw, "PARTITION_SHA256", fw.digest(table))
        table_patch.start()
        self.addCleanup(table_patch.stop)
        (self.build / "bootloader").mkdir()
        args = "--flash-mode dio --flash-freq 80m --flash-size keep\n"
        args += "".join(f"{offset:#x} {name}\n" for offset, (name, _) in fw.REGIONS.items())
        (self.build / "flash_args").write_text(args)
        self.make_board("s3-175")

    def make_board(self, board):
        ident = "waveshare_" + board.replace("-", "_")
        cfg = [f'MUSE_BOARD_ID="{ident}"', f'MUSE_DEVICE_MODEL_ID="muse-gadget-waveshare-{board}"',
               f'MUSE_BOARD_{ident.upper()}=y', f'ESPTOOLPY_FLASHSIZE="{fw.FLASH_MB[board]}MB"',
               'IDF_TARGET="esp32s3"', 'MUSE_ENABLED=y', 'SPIRAM_MODE_OCT=y',
               'PARTITION_TABLE_CUSTOM_FILENAME="partitions_muse.csv"', 'MUSE_S3_CONVERSATION=y',
               'GADGET_SDK_TOKEN=""', 'MUSE_AVATAR_ANIMATIONS_PACK=""', 'HOMEHUB_OTA_ENABLED=y',
               'BOOTLOADER_APP_ROLLBACK_ENABLE=y']
        lines = ["CONFIG_" + setting for setting in cfg]
        for name in ("sdkconfig.live-voice", "sdkconfig.avatars"):
            lines.extend((fw.ROOT / name).read_text().splitlines())
        (self.build / "sdkconfig").write_text("\n".join(lines) + "\n")
        (self.build / "muse-gadget.bin").write_bytes(image(board, True))
        (self.build / "bootloader/bootloader.bin").write_bytes(image(board, False))

    def test_three_model_packages_have_only_expected_files(self):
        for board in fw.FLASH_MB:
            with self.subTest(board=board):
                self.make_board(board)
                files = fw.payload(board, self.build, "01234567")
                with ZipFile(fw.package(board, files, self.build)) as archive:
                    manifest = json.loads(archive.read("manifest.json"))
                    self.assertEqual(manifest["board"], board)
                    self.assertEqual(manifest["flash_mb"], 32 if board == "s3-175c" else 16)
                    self.assertEqual(set(archive.namelist()), {
                        "bootloader/bootloader.bin", "partition_table/partition-table.bin",
                        "ota_data_initial.bin", "muse-gadget.bin", "flash_args",
                        "manifest.json", "SHA256SUMS.txt", "README.txt"})

    def test_reject_wrong_model_even_at_same_size(self):
        for board in ("s3-18", "s3-175c"):
            (self.build / "muse-gadget.bin").write_bytes(image(board, True))
            with self.assertRaises(SystemExit):
                fw.payload("s3-175", self.build, "01234567")

    def test_reject_changed_profile(self):
        for item in ('GADGET_SDK_TOKEN="example"', 'MUSE_GADGET_BLE_AUDIO=y',
                     'MUSE_VOICE_ECHO_PROBE=y', 'MUSE_POWER_TEST=y'):
            self.make_board("s3-175")
            with (self.build / "sdkconfig").open("a") as f:
                f.write("CONFIG_" + item + "\n")
            with self.assertRaises(SystemExit):
                fw.payload("s3-175", self.build, "01234567")

    def test_reject_stale_version_and_bad_images(self):
        with self.assertRaises(SystemExit):
            fw.payload("s3-175", self.build, "87654321")
        for name, data in (("bootloader/bootloader.bin", image("s3-175c", False)),
                           ("muse-gadget.bin", b"\0" + image("s3-175", True)[1:]),
                           ("partition_table/partition-table.bin", b"bad")):
            self.make_board("s3-175")
            (self.build / name).write_bytes(data)
            with self.assertRaises(SystemExit):
                fw.payload("s3-175", self.build, "01234567")
