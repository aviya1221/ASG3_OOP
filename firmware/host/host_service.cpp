// The firmware's AllocationService built for the PC: reads protocol lines on stdin
// and writes the replies on stdout, with the same line buffer as the board.
// Used by the parity check (python -m app.elevator_sim.parity --transport process),
// so the C++ port is compared with the Python methods without a board.
// Build: see firmware/README.md ("Check the port on the PC").
#include <stdio.h>
#include <string.h>

#include "../lib/alloc/service.h"

static char g_line[alloc::kMaxLine];
static char g_reply[256];

int main() {
  alloc::AllocationService service;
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
    size_t n = overflow ? alloc::AllocationService::tooLong(g_reply, sizeof g_reply)
                        : service.handleLine(g_line, len, g_reply, sizeof g_reply);
    fwrite(g_reply, 1, n, stdout);
    fputc('\n', stdout);
    fflush(stdout);
    len = 0;
    overflow = false;
  }
  return 0;
}
