"""Exercise the real wake task with the SDK's fake microphone, clock and call queue."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ESP = HERE.parents[1] / "sdk" / "esp32"
sys.path.insert(0, str(ESP / "tests"))
from test_muse_wakeword import WakeWordCallGlue


def run():
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        for name in ("muse_wakeword_glue.c", "muse_wakeword_glue.h", "muse_input.h",
                     "muse_press_order.h", "muse_wake_policy.h", "muse_phrase.h"):
            shutil.copyfile(ESP / "components/muse" / name, stage / name)
        for name in WakeWordCallGlue.STUBS:
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_text('#include "muse_wakeword_glue_fakes.h"\n')
        (stage / "sdkconfig.h").write_text("""#pragma once
#define CONFIG_MUSE_BOARD_WAVESHARE_S3_175C 1
#define CONFIG_MUSE_WAKEWORD_ENABLE 1
#define CONFIG_MUSE_REALTIME_VOICE 1
#define CONFIG_MUSE_WAKEWORD_STARTS_CALL 1
#define CONFIG_MUSE_LONG_NOTES 1
#define CONFIG_MUSE_WAKEWORD_START_TIMEOUT_MS 2500
#define CONFIG_MUSE_WAKEWORD_END_SILENCE_MS 700
#define CONFIG_MUSE_WAKEWORD_MAX_CAPTURE_MS 15000
""")
        binary = stage / ("filming.exe" if os.name == "nt" else "filming")
        compiler = shlex.split(os.environ.get("CC", "cc"))
        ww = ESP / "components/muse_wakeword"
        subprocess.run([*compiler, "-std=gnu11", "-O1", "-UNDEBUG", "-I", str(stage), "-I", str(ESP / "tests"),
                        "-I", str(ww / "include"), str(HERE / "filming_test.c"),
                        str(ww / "muse_wakeword_core.c"), "-lm", "-o", str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    run()
