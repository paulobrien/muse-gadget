"""Build a local or public Web Serial installer using the validated Wi-Fi profile."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from package_firmware import payload  # noqa: E402


def prepare(public=False, board_only=None, *, wake_word=False, round_termination_25=False):
    if round_termination_25 and (not public or not wake_word or board_only == "s3-18"):
        raise SystemExit("Select the public 1.75C wake build for 25 mA termination.")
    if wake_word and not public:
        raise SystemExit("Use --wake-word with the signed --public staging path.")
    if board_only and not public:
        raise SystemExit("--board is only supported for public releases")
    git = ["git", "-C", str(ROOT / "sdk")]
    rev = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(git + ["status", "--porcelain"]):
        raise SystemExit("Use a clean SDK checkout.")
    pin = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD:sdk"], text=True).strip()
    if rev != pin:
        raise SystemExit("Check out the SDK revision pinned by the parent project.")
    # Keep the local identical-app workflow independent of public builds.
    builds = {"s3-18": Path.home() / "esp/b18exp"}
    stage = HERE / ".stage"
    if public:
        builds = {"s3-18": ROOT / "sdk/esp32/build-pub", "s3-175c": ROOT / "sdk/esp32/build-pc"}
        if round_termination_25:
            builds["s3-175c"] = ROOT / "sdk/esp32/build-iterm"
        stage = stage / "preview"
    stage.mkdir(parents=True, exist_ok=True)
    profiles = {}
    if board_only:
        # Preserve the other board's signed release, including its own SDK pin.
        # Fail closed if the local baseline is stale or has been modified.
        from preview import BASE, check, verify
        previous = json.loads((stage / "profiles.json").read_text(encoding="utf-8"))
        check(stage / "site", previous)
        verify(stage / "site", BASE)
    for board, build in builds.items():
        if board_only and board != board_only:
            info = previous[board]
            for name in [f"{board}.ota", *(part["path"] for part in info["parts"])]:
                if (stage / name).read_bytes() != (stage / "site" / name).read_bytes():
                    raise SystemExit(f"Staged {board} release differs from the live site")
            profiles[board] = info
            print("Preserved", board, info["version"])
            continue
        signed = (build / "community.bin").read_bytes() if public else None
        files = payload(board, build, rev, signed_app=signed, wake_word=wake_word,
                        round_termination_25=round_termination_25 and board == "s3-175c")
        info = json.loads(files["manifest.json"])
        if f"muse-gadget-waveshare-{board}\0".encode() not in files["muse-gadget.bin"]:
            raise SystemExit(f"Application does not identify as {board}.")
        if public:
            from release import validate_release
            feed = (build / "community.ota").read_bytes()
            validate_release(board, info["version"], signed, feed)
            (stage / f"{board}.ota").write_bytes(feed)
            info["channel"] = "community-preview"
        for part in info["parts"]:
            data = files[part["path"]]
            part["path"] = part["sha256"] + ".bin"
            (stage / part["path"]).write_bytes(data)
        profiles[board] = info
        print("Prepared", board, info["version"])
    build_site(stage, profiles, public)


def build_site(stage, profiles, public):
    if public:
        from pocket import BOARD, stage_pocket
        profiles[BOARD] = stage_pocket(stage)
    (stage / "profiles.json").write_text(json.dumps(profiles), encoding="utf-8")
    subprocess.run(["node", "build.mjs"] + (["--public"] if public else []), cwd=HERE, check=True)
    if public:
        from preview import finish
        finish(stage / "site", profiles)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true", help="Stage a clean public preview separately from the local installer")
    parser.add_argument("--board", choices=["s3-18", "s3-175c"],
                        help="Update one public board while retaining the verified live release for the other")
    parser.add_argument("--wake-word", action="store_true", help="Expect signed builds with optional wake listening")
    parser.add_argument("--round-termination-25", action="store_true",
                        help="Use the guarded 1.75C charger build for USB and OTA")
    parser.add_argument("--refresh-site", action="store_true", help="Reuse both staged signed AMOLED releases")
    args = parser.parse_args()
    if args.refresh_site:
        if not args.public or args.board or args.wake_word or args.round_termination_25:
            parser.error("Use --refresh-site with --public only")
        from preview import STAGE
        from release import validate_release
        previous = json.loads((STAGE / "profiles.json").read_text(encoding="utf-8"))
        profiles = {}
        for board in ("s3-18", "s3-175c"):
            info = previous[board]
            app = (STAGE / info["parts"][-1]["path"]).read_bytes()
            validate_release(board, info["version"], app, (STAGE / (board + ".ota")).read_bytes())
            profiles[board] = info
        build_site(STAGE, profiles, True)
    else:
        prepare(args.public, args.board, wake_word=args.wake_word, round_termination_25=args.round_termination_25)
