// Loopback fixture for the actual firmware HTTP and DNS handlers.
#include "portal_server.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    static portal_server_t server;
    portal_join_t join = {0};
    if (!portal_listen(&server, "127.0.0.1", 18080, 15353)) return 2;
    puts("ready");
    fflush(stdout);
    int rc;
    do {
        rc = portal_poll(&server, "phone page", "{\"ticket\":\"test\",\"aps\":[]}", "test", &join);
    } while (!rc);
    portal_shutdown(&server);
    if (rc != 1) return 3;
    for (size_t i = 0; i < sizeof(server.request); i++) if (server.request[i]) return 4;
    return strcmp(join.ssid, getenv("TEST_SSID")) || strcmp(join.password, getenv("TEST_KEY"));
}
