// SPDX-License-Identifier: Apache-2.0
// Exercise the actual hotspot teardown with a stalled AP or a failed return to STA.
#include <assert.h>
#include <stdbool.h>
typedef int esp_netif_config_t;
typedef int esp_netif_t;
typedef int muse_portal_state_t;
typedef struct { int config, server; } session_t;
enum { ESP_OK, WIFI_MODE_AP, WIFI_MODE_STA, WIFI_IF_AP, PORTAL_UNAVAILABLE, PORTAL_CANCELLED };
enum { NORMAL, AP_STUCK, STA_MODE_ERROR, STA_START_ERROR };
static int fault, mode, restarts, destroyed, shutdowns, waits, ap_id;
#define ESP_NETIF_DEFAULT_WIFI_AP() 0
#define esp_netif_new(cfg) ((void)(cfg), &ap_id)
#define esp_netif_attach_wifi_ap(ap) ESP_OK
#define esp_wifi_set_default_wifi_ap_handlers() ESP_OK
#define esp_wifi_set_config(iface, config) ESP_OK
#define ready(ap, s) true
#define serve(s) PORTAL_CANCELLED
#define portal_shutdown(server) (++shutdowns)
#define esp_netif_is_netif_up(ap) (fault == AP_STUCK)
#define vTaskDelay(ticks) (++waits)
#define esp_netif_destroy_default_wifi(ap) (++destroyed)
#define muse_restart_failure_soon() (++restarts)
static int esp_wifi_stop(void) { return ESP_OK; }
static int esp_wifi_set_mode(int next) {
    mode = next;
    return mode == WIFI_MODE_STA && fault == STA_MODE_ERROR;
}
static int esp_wifi_start(void) { return mode == WIFI_MODE_STA && fault == STA_START_ERROR; }
#include "hotspot_under_test.c"
int main(void) {
    for (fault = NORMAL; fault <= STA_START_ERROR; ++fault) {
        session_t session = {0};
        restarts = destroyed = shutdowns = waits = 0;
        int result = hotspot(&session);
        assert(shutdowns == 1);
        assert(waits == (fault == AP_STUCK ? 50 : 0));
        if (fault == NORMAL) {
            assert(result == PORTAL_CANCELLED && !restarts && destroyed == 1);
        } else {
            assert(result == PORTAL_UNAVAILABLE && restarts == 1 && !destroyed);
        }
    }
}
