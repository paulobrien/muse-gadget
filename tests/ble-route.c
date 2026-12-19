// Host test of the actual Muse routing policy. No Bluetooth radio required.
#include "mg_route.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    unsigned wifi=0, ble=0, queued=0, held=0;
    for (unsigned bits=0; bits<256; ++bits) {
        mg_route_inputs_t p = {
            .client_connected=bits & 1, .client_ready=bits & 2,
            .ptt_enabled=bits & 4, .wifi_ready=bits & 8,
            .queue_available=bits & 16, .queue_enabled=bits & 32,
            .unproven=bits & 64, .held_ok=bits & 128
        };
        const mg_route_t r=mg_route_decide(MG_POLICY_AUTO,&p);
        const bool phone=p.client_connected && p.client_ready && p.ptt_enabled && !p.unproven;
        assert((r==MG_ROUTE_BLE)==phone);
        assert((r==MG_ROUTE_HELD)==(!phone && !p.wifi_ready && p.client_connected && p.held_ok));
        assert((r==MG_ROUTE_QUEUE)==(!p.client_connected && !p.wifi_ready &&
                                     p.queue_available && p.queue_enabled));
        assert(mg_route_decide(MG_POLICY_WIFI_ONLY,&p)==MG_ROUTE_WIFI);
        assert(mg_route_decide(MG_POLICY_BLE_ONLY,&p)!=MG_ROUTE_WIFI);
        wifi+=r==MG_ROUTE_WIFI;
        ble+=r==MG_ROUTE_BLE;
        held+=r==MG_ROUTE_HELD;
        queued+=r==MG_ROUTE_QUEUE;
    }
    assert(wifi+ble+held+queued==256);
    printf("256 flag combinations, three policies. Auto selections: Wi-Fi path %u, BLE %u, queue %u, held %u\n",
           wifi,ble,queued,held);
}
