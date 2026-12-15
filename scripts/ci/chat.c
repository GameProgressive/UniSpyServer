/* Exercise the original SDK login methods and verify the final 001 nickname. */
#include "Chat/chat.h"
#include <stdio.h>
#include <string.h>

static int ready;
static void connected(CHAT chat, CHATBool ok, int reason, void *context) {
    ready = ok ? 1 : -1;
}

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    int unique = !strcmp(argv[1], "unique");
    int ns = !strcmp(argv[1], "zero") ? 0 : 7;
    chatGlobalCallbacks callbacks = {0};
    CHAT chat = chatConnectLogin("127.0.0.1", 6667, ns,
        unique ? NULL : "probe@example.com", unique ? NULL : "sdkuser",
        unique ? "UniqueSeven" : NULL, "test1234", "Test", "gmtest", "HA6zkS",
        &callbacks, NULL, NULL, connected, NULL, CHATFalse);
    if (!chat) return 2;
    for (int i = 0; i < 500 && !ready; i++) {
        chatThink(chat);
        msleep(10);
    }
    if (ready != 1) return 3;
    int failed = strcmp(chatGetNick(chat), ns ? "UniqueSeven" : "sdkuser") != 0;
    chatDisconnect(chat);
    return failed;
}
