"""Pin the five public Home Link parts from the tested Pocket-Dongle page."""
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
PROFILE = json.loads((HERE / "pocket.json").read_text(encoding="utf-8"))
BOARD = PROFILE["board"]
BASE = "https://paulobrien.github.io/muse-gadget-sdk-upstream/firmware/pocket-dongle-s3/"
FILES = ("bootloader", "partition-table", "ota_data_initial", "phy_init_data", "muse-gadget")


def check_parts(folder):
    for part in PROFILE["parts"]:
        data = (folder / part["path"]).read_bytes()
        if len(data) != part["size"] or sha256(data).hexdigest() != part["sha256"]:
            raise SystemExit("Unexpected Pocket-Dongle-S3 firmware. Check the pinned release.")
    if (b"muse-gadget-pocket-dongle-s3" not in data or
            data[48:80].split(b"\0", 1)[0] != PROFILE["version"].encode("ascii")):
        raise SystemExit("Wrong Home Link app or version")


def stage_pocket(stage):
    # Never fetch firmware or select a version from the browser at run time.
    for part, name in zip(PROFILE["parts"], FILES, strict=True):
        path = stage / part["path"]
        if path.exists():
            continue
        url = BASE + part["sha256"][:16] + "-" + name + ".bin"
        with urlopen(url, timeout=45) as response:
            data = response.read(part["size"] + 1)
        if len(data) != part["size"] or sha256(data).hexdigest() != part["sha256"]:
            raise SystemExit("Unexpected Pocket-Dongle-S3 download")
        path.write_bytes(data)
    check_parts(stage)
    return PROFILE
