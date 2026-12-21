"""Build a local Web Serial installer using the validated Wi-Fi profile."""
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from package_firmware import payload  # noqa: E402


def prepare():
    git = ["git", "-C", str(ROOT / "sdk")]
    rev = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(git + ["status", "--porcelain"]):
        raise SystemExit("Use a clean SDK checkout.")
    pin = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD:sdk"], text=True).strip()
    if rev != pin:
        raise SystemExit("Check out the SDK revision pinned by the parent project.")
    files = payload("s3-18", Path.home() / "esp/b18exp", rev)
    info = json.loads(files["manifest.json"])
    if b"muse-gadget-waveshare-s3-18\0" not in files["muse-gadget.bin"]:
        raise SystemExit("Application does not identify as S3-18.")
    stage = HERE / ".stage"
    stage.mkdir(exist_ok=True)
    for part in info["parts"]:
        data = files[part["path"]]
        part["path"] = part["sha256"] + ".bin"
        (stage / part["path"]).write_bytes(data)
    (stage / "manifest.json").write_text(json.dumps(info), encoding="utf-8")
    subprocess.run(["node", "build.mjs"], cwd=HERE, check=True)
    print("Prepared S3-18 V2", info["version"])


if __name__ == "__main__":
    prepare()
