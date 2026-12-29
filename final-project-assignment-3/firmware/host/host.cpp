// The board's program as a PC program: lines on stdin, replies on stdout, the same line buffer.
// board.py uses it to check the code without a board. The build command is in board.py.
#include <stdio.h>

#include "../lib/choose/service.h"

static char g_line[choose::kMaxLine];
static char g_reply[choose::kMaxReply];

int main(int argc, char**) {
  if (argc > 1) {                          // any argument: only print the static memory
    printf("%u\n", (unsigned)choose::Service::tableBytes());
    return 0;
  }
  choose::Service service;
  size_t len = 0;
  bool overflow = false;
  int c;
  while ((c = getchar()) != EOF) {
    if (c == '\r') continue;
    if (c != '\n') {
      if (len + 1 < sizeof g_line) g_line[len++] = (char)c;
      else overflow = true;
      continue;
    }
    size_t n = overflow ? choose::Service::tooLong(g_reply) : service.handleLine(g_line, len, g_reply);
    fwrite(g_reply, 1, n, stdout);
    fputc('\n', stdout);
    fflush(stdout);
    len = 0;
    overflow = false;
  }
  return 0;
}
