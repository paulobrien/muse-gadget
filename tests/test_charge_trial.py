# SPDX-License-Identifier: Apache-2.0
"""Exercise the production AXP2101 reads and the opt-in, one-bit change without hardware."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PMU = ROOT / "sdk/esp32/components/muse/muse_pmu.c"


@unittest.skipUnless(shutil.which("cc"), "requires a host C compiler")
class ChargeTrial(unittest.TestCase):
    def test_termination_and_voltage(self):
        source = PMU.read_text(encoding="utf8")
        voltage = source[source.index("static uint16_t battery_mv("):
                         source.index("static esp_err_t read_power_state(")]
        trial = source[source.index("#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C && CONFIG_MUSE_ROUND_TERMINATION_25MA"):
                       source.index("/*\n * (muse_charge_dark.h)")]
        registers = "\n".join(line for line in source.splitlines()
                              if line.startswith(("#define REG_STATUS", "#define REG_VBAT")))
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "test"
            for board, option in ((0, 1), (1, 0), (1, 1)):
                unit = registers + "\n" + FAKE + voltage + trial + MAIN
                subprocess.run(["cc", "-std=c11", "-Wall", "-Werror",
                                f"-DCONFIG_MUSE_BOARD_WAVESHARE_S3_175C={board}",
                                f"-DCONFIG_MUSE_ROUND_TERMINATION_25MA={option}",
                                "-x", "c", "-", "-o", exe], input=unit, text=True, check=True)
                subprocess.run([exe], check=True)


FAKE = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef int esp_err_t;
enum { ESP_OK, ESP_FAIL, ESP_ERR_INVALID_STATE };
static uint8_t regs[256];
static int writes, reads, fail_at, fail_write, ignored, adc, flip, switch_at, next;

static void reset(void) {
    memset(regs,0,sizeof(regs));
    regs[0]=0x38; regs[1]=0x33;
    regs[0x62]=8; regs[0x63]=1; regs[0x64]=2; regs[0x67]=0xe6;
    writes=reads=fail_at=fail_write=ignored=flip=switch_at=next=0;
    adc=4099;
}
static esp_err_t rd(uint8_t r,uint8_t *v) {
    if (++reads==fail_at) return ESP_FAIL;
    if (reads==switch_at) adc=next;
    if (r==REG_VBAT_H) {
        *v=adc>>8;
        if (flip) adc=adc==4099?4048:4099;
    } else if (r==REG_VBAT_L) *v=adc&255;
    else *v=regs[r];
    return ESP_OK;
}
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C && CONFIG_MUSE_ROUND_TERMINATION_25MA
static esp_err_t wr(uint8_t r,uint8_t v) {
    assert(++writes==1 && r==0x63 && regs[r]==1 && v==0x11);
    if (fail_write) return ESP_FAIL;
    if (!ignored) regs[r]=v;
    return ESP_OK;
}
#endif
"""


MAIN = r"""
int main(void) {
    reset(); adc=4097; switch_at=2; next=4048;
    assert(battery_mv()==4048);
    reset(); adc=4048; switch_at=2; next=4097;
    assert(battery_mv()==4097);
    reset(); adc=4304;
    assert(battery_mv()==4304);  /* do not hide a genuine high reading */
    reset(); flip=1;
    assert(battery_mv()==0 && reads==9);
#if CONFIG_MUSE_BOARD_WAVESHARE_S3_175C && CONFIG_MUSE_ROUND_TERMINATION_25MA
    reset();
    assert(enable_round_termination()==ESP_OK && writes==1 && regs[0x63]==0x11);
    int read_count=reads;
    assert(enable_round_termination()==ESP_OK && writes==1);
    for (int k=1;k<=read_count;k++) {
        reset(); fail_at=k;
        assert(enable_round_termination()!=ESP_OK && writes==(k==read_count));
    }
    for (int i=0;i<256;i++) {
        if (i==1) continue;
        reset(); regs[0x63]=i;
        int rc=enable_round_termination();
        assert((rc==ESP_OK)==(i==0x11) && !writes);
    }
    reset(); switch_at=8; next=4048;
    assert(enable_round_termination()!=ESP_OK && !writes);
    const uint8_t invalid[][2]={{0,0x18},{0,0x08},{0x62,10},{0x64,3},{0x67,0xa6},{0,0x30},
        {0,0x39},{0,0x3a},{0,0x3c},{1,0x3b},{1,0x36},{1,0x73}};
    for (unsigned i=0;i<sizeof(invalid)/sizeof(*invalid);i++) {
        reset(); regs[invalid[i][0]]=invalid[i][1];
        assert(enable_round_termination()!=ESP_OK && !writes);
    }
    reset(); flip=1; assert(enable_round_termination()!=ESP_OK && !writes);
    reset(); adc=4100; assert(enable_round_termination()==ESP_OK && writes==1 && regs[0x63]==0x11);
    reset(); adc=4101; assert(enable_round_termination()!=ESP_OK && !writes);
    const uint8_t config[] = {0x62, 0x64, 0x67};
    for (unsigned i=0; i<sizeof(config); ++i) {
        for (unsigned value=0; value<256; ++value) {
            reset();
            if (regs[config[i]]==value) continue;
            regs[config[i]]=value;
            assert(enable_round_termination()!=ESP_OK && !writes);
        }
    }
    reset(); adc=4304; assert(enable_round_termination()!=ESP_OK && !writes);
    reset(); adc=0; assert(enable_round_termination()!=ESP_OK && !writes);
    reset(); fail_write=1; assert(enable_round_termination()!=ESP_OK && writes==1);
    reset(); ignored=1; assert(enable_round_termination()!=ESP_OK && writes==1);
#endif
    return 0;
}
"""
