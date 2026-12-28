"""Exercise the AMOLED opt-in and microphone policy without a microphone."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
MUSE = ROOT / 'sdk/esp32/components/muse'


class WakePolicy(unittest.TestCase):
    def test_all_modes_and_blockers(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'policy'
            subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra',
                            '-Werror', '-I', str(MUSE), '-x', 'c', '-', '-o', str(target)],
                           input=r"""
#include "muse_wake_policy.h"
#include <assert.h>
#include <string.h>
int main(void) {
    unsigned mode = 0;
    assert(!strcmp(muse_wake_label(mode), "Off"));
    mode = muse_wake_next(mode);
    assert(!strcmp(muse_wake_label(mode), "Screen on"));
    mode = muse_wake_next(mode);
    assert(!strcmp(muse_wake_label(mode), "Screen or USB"));
    assert(muse_wake_next(mode) == 0 && muse_wake_next(255) == 0);
    for (unsigned setting = 0; setting < 256; setting++) {
        for (unsigned f = 0; f < 128; f++) {
            bool asleep = f & 1, usb = f & 2, away = f & 4;
            bool locked = f & 8, mute = f & 16, quiet = f & 32, notes = f & 64;
            bool ok = muse_wake_allowed(setting, asleep, usb, !away, locked, mute, quiet, notes);
            bool active = (setting == 1 || setting == 2) && !asleep;
            bool powered = setting == 2 && usb;
            assert(ok == ((active || powered) && !(f & 124)));
        }
    }
}
""", text=True, check=True)
            subprocess.run([str(target)], check=True)


if __name__ == '__main__':
    unittest.main()
