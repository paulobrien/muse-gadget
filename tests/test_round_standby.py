"""Exercise the 1.75C power transitions against fake GPIO and IMU registers."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ESP = ROOT / "sdk/esp32"
MUSE = ESP / "components/muse"


class RoundStandby(unittest.TestCase):
    def test_interrupt_and_recovery(self):
        self.run_board("175C", "round_standby.c", (
            "lift", "button", "bump", "miss", "pin", "timeout", "disable", "drift",
            "schedule", "face", "slow", "legacy", "silent", "reset", "repeat", "spurious",
        ))

    def test_square_fifo(self):
        self.run_board("18", "square_fifo.c", (
            "lift", "button", "timeout", "disable", "schedule", "wrap", "overflow",
            "partial", "empty", "read", "start", "oversize", "slow", "late", "legacy", "four", "delay",
        ))

    def run_board(self, board, harness, cases):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in ("freertos", "driver"):
                (work / name).mkdir()
            for name in ("freertos/task.h", "driver/gpio.h", "esp_sleep.h", "muse_settings.h",
                         "muse_state.h", "esp_log.h", "esp_check.h", "freertos/FreeRTOS.h"):
                (work / name).touch()
            (work / "sdkconfig.h").write_text(f"""
#define CONFIG_MUSE_BOARD_WAVESHARE_S3_{board} 1
#define CONFIG_MUSE_MOTION_GESTURES 1
#define CONFIG_MUSE_SCREEN_ROTATION 1
#define CONFIG_MUSE_LONG_NOTES 1
#define CONFIG_MUSE_S3_CONVERSATION 1
""")
            (work / "muse_board.h").write_text("""
#pragma once
#include "esp_err.h"
#include "muse_motion_core.h"
#include <stddef.h>
#include <time.h>
bool muse_settings_quiet_hours(void);
unsigned muse_settings_quiet_hour(bool end);
#define ESP_ERR_NOT_FINISHED 0x10c
#define ESP_ERR_NOT_FOUND 0x105
#define ESP_LOGW(...) ((void)0)
#define ESP_RETURN_ON_ERROR(call, ...) do { int r = (call); if(r) return r; } while(0)
#define BIT64(n) (1ULL << (n))
#define pdMS_TO_TICKS(ms) (ms)
#define pdFALSE 0
#define portYIELD_FROM_ISR(x) ((void)(x))
enum { GPIO_NUM_21 = 21, GPIO_INTR_HIGH_LEVEL = 5, GPIO_MODE_INPUT, GPIO_PULLDOWN_ENABLE };
typedef int BaseType_t;
typedef void *TaskHandle_t;
typedef struct { unsigned long long pin_bit_mask; int mode, pull_down_en; } gpio_config_t;
typedef struct { int (*motion_enable)(bool); int (*motion_read)(muse_motion_sample_t *); } board_t;
extern const board_t *muse_board;
int gpio_config(const gpio_config_t *in);
int gpio_intr_enable(int pin), gpio_intr_disable(int pin), gpio_get_level(int pin);
int gpio_wakeup_enable(int pin, int level), gpio_wakeup_disable(int pin);
int esp_sleep_enable_gpio_wakeup(void), muse_gpio_isr_service(void);
int gpio_isr_handler_add(int pin, void (*handler)(void *), void *arg);
void vTaskNotifyGiveFromISR(TaskHandle_t owner, int *woken);
TaskHandle_t xTaskGetCurrentTaskHandle(void);
void vTaskDelay(int ticks);
bool muse_state_asleep(void), muse_settings_lift_wake(void), muse_settings_face_down_quiet(void);
int muse_settings_rotation(void), muse_settings_upright(void);
""")
            shutil.copy(MUSE / "muse_motion.c", work)
            subprocess.run([
                "cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
                "-I", work, "-I", MUSE, "-I", ESP / "tests/pmu_fakes",
                "-include", work / "muse_board.h", ROOT / "tests" / harness,
                work / "muse_motion.c", MUSE / "muse_motion_core.c", MUSE / "boards/qmi8658_motion.c",
                "-lm", "-o", work / "test",
            ], check=True)
            for case in cases:
                with self.subTest(case=case):
                    subprocess.run([work / "test", case], check=True, timeout=5)
