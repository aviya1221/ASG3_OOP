#include "service.h"

#include <stdio.h>
#include <string.h>

#include "json_reader.h"

// The calculation itself is the file that the PC uses, with tables that fit on the board.
// A state that does not fit is answered with an error, never with a wrong car.
#define CORE_LEVELS 64
#define CORE_CARS 8
#define CORE_ITEMS 128
#include "../../../core.cpp"

namespace choose {

namespace {

const long kBig = 1000000;
const int kMaxNumbers = 9 + CORE_LEVELS + 6 * CORE_ITEMS;   // one car as read_car wants it

struct Msg {
  char type[16];
  long n, proto, nlev, cars, cap, src, dst, exclude;
  double now, t_open, t_close, t_p, price;
  double tf[CORE_LEVELS], ds[CORE_LEVELS];
  int ntf, nds, ncars;
  unsigned seen;
};

enum : unsigned {
  F_TYPE = 1u << 0, F_N = 1u << 1, F_PROTO = 1u << 2, F_NLEV = 1u << 3, F_CARS = 1u << 4,
  F_CAP = 1u << 5, F_TOPEN = 1u << 6, F_TCLOSE = 1u << 7, F_TP = 1u << 8, F_PRICE = 1u << 9,
  F_TF = 1u << 10, F_DS = 1u << 11, F_NOW = 1u << 12, F_SRC = 1u << 13, F_DST = 1u << 14,
  F_NOT = 1u << 15, F_STATE = 1u << 16,
};
const unsigned kHello = F_TYPE | F_N | F_PROTO | F_NLEV | F_CARS | F_CAP | F_TOPEN | F_TCLOSE |
                        F_TP | F_PRICE | F_TF | F_DS;
const unsigned kChoose = F_TYPE | F_N | F_NOW | F_SRC | F_DST | F_NOT | F_STATE;

Core g_core;                 // static: no heap
Msg g_msg;
int g_v[kMaxNumbers];

size_t error(char* out, long n, const char* reason) {
  return (size_t)snprintf(out, kMaxReply, "{\"type\":\"error\",\"n\":%ld,\"reason\":\"%s\"}", n, reason);
}

bool readTable(JsonReader& r, double* out, int& count) {
  count = 0;
  if (!r.expect('[')) return false;
  do {
    if (count >= CORE_LEVELS) return false;
    if (!r.readNumber(out[count++])) return false;
  } while (r.consume(','));
  return r.expect(']');
}

// One car, checked and handed to core.cpp. `full` is set if it does not fit in the tables.
bool readCar(JsonReader& r, int index, bool& full) {
  const int nlev = g_core.nlev;
  double t0, door_t;
  long x;
  auto number = [&](long lo, long hi) { return r.expect(',') && r.readInt(x, lo, hi); };
  if (!r.expect('[') || !r.readNumber(t0) || !r.expect(',') || !r.readNumber(door_t)) return false;

  static const long lo[9] = {0, 0, -1, -1, 0, 0, 0, 0, 0};
  const long hi[9] = {4, nlev - 1, 1, 1, nlev - 1, nlev - 1, kBig, kBig, CORE_ITEMS};
  int m = 0;
  for (int i = 0; i < 9; i++) {
    if (!number(lo[i], hi[i])) return false;
    g_v[m++] = (int)x;
  }
  const int pickups = g_v[8];
  // a moving car must have its target ahead of it, or the search for its position never ends
  if (g_v[0] == MOVING && (g_v[5] - g_v[4]) * g_v[2] <= 0) return false;

  for (int f = 0; f < nlev; f++) g_v[m + f] = 0;
  if (!number(0, nlev)) return false;
  for (long j = x; j > 0; j--) {
    if (!number(0, nlev - 1)) return false;
    int f = (int)x;
    if (!number(1, kBig)) return false;
    g_v[m + f] = (int)x;
  }
  m += nlev;
  for (int j = 0; j < pickups; j++) {
    if (!number(0, nlev - 1)) return false;
    int floor = (int)x;
    if (!number(-1, 1) || x == 0) return false;
    int dir = (int)x;
    if (!number(1, kBig)) return false;
    int people = (int)x;
    if (!number(1, nlev)) return false;
    int groups = (int)x;
    if (m + 4 + 2 * groups > kMaxNumbers) { full = true; return false; }
    g_v[m++] = floor; g_v[m++] = dir; g_v[m++] = people; g_v[m++] = groups;
    for (int q = 0; q < groups; q++) {
      if (!number(0, nlev - 1)) return false;
      g_v[m++] = (int)x;
      if (!number(1, kBig)) return false;
      g_v[m++] = (int)x;
    }
  }
  if (!r.expect(']')) return false;
  full = read_car(&g_core, index, g_v, t0, door_t, true) != 0;
  return !full;
}

}  // namespace

size_t Service::tooLong(char* out) { return error(out, -1, "too_long"); }
size_t Service::tableBytes() { return sizeof g_core + sizeof g_msg + sizeof g_v; }

size_t Service::handleLine(const char* line, size_t len, char* out) {
  if (len + 1 > kMaxLine) return tooLong(out);
  Msg& m = g_msg;
  m.seen = 0;
  m.n = -1;
  m.type[0] = '\0';
  JsonReader r(line, len);
  bool ok = r.expect('{'), full = false;
  while (ok) {
    char key[16];
    ok = r.readString(key, sizeof key) && r.expect(':');
    if (!ok) break;
    unsigned bit = 0;
    if (!strcmp(key, "type")) ok = r.readString(m.type, sizeof m.type), bit = F_TYPE;
    else if (!strcmp(key, "n")) ok = r.readInt(m.n, 0, 2147483647L), bit = F_N;
    else if (!strcmp(key, "proto")) ok = r.readInt(m.proto, 0, kBig), bit = F_PROTO;
    else if (!strcmp(key, "nlev")) ok = r.readInt(m.nlev, 2, kBig), bit = F_NLEV;
    else if (!strcmp(key, "cap")) ok = r.readInt(m.cap, 1, kBig), bit = F_CAP;
    else if (!strcmp(key, "t_open")) ok = r.readNumber(m.t_open), bit = F_TOPEN;
    else if (!strcmp(key, "t_close")) ok = r.readNumber(m.t_close), bit = F_TCLOSE;
    else if (!strcmp(key, "t_p")) ok = r.readNumber(m.t_p), bit = F_TP;
    else if (!strcmp(key, "price")) ok = r.readNumber(m.price), bit = F_PRICE;
    else if (!strcmp(key, "tf")) ok = readTable(r, m.tf, m.ntf), bit = F_TF;
    else if (!strcmp(key, "ds")) ok = readTable(r, m.ds, m.nds), bit = F_DS;
    else if (!strcmp(key, "now")) ok = r.readNumber(m.now), bit = F_NOW;
    else if (!strcmp(key, "src")) ok = r.readInt(m.src, 0, kBig), bit = F_SRC;
    else if (!strcmp(key, "dst")) ok = r.readInt(m.dst, 0, kBig), bit = F_DST;
    else if (!strcmp(key, "not")) ok = r.readInt(m.exclude, -1, kBig), bit = F_NOT;
    else if (!strcmp(key, "cars") && !strcmp(m.type, "hello"))
      ok = r.readInt(m.cars, 1, kBig), bit = F_CARS;
    else if (!strcmp(key, "cars")) {             // the state: read straight into the tables
      if (!ready_) return error(out, m.n, "no_hello");
      ok = r.expect('[');
      m.ncars = 0;
      do {
        ok = ok && m.ncars < g_core.ncars && readCar(r, m.ncars, full);
        m.ncars++;
      } while (ok && r.consume(','));
      ok = ok && r.expect(']');
      bit = F_STATE;
    } else ok = r.skipValue();
    m.seen |= bit;
    if (!r.consume(',')) break;
  }
  if (full) return error(out, m.n, "too_many_stops");
  if (!ok || !r.expect('}') || !r.atEnd()) return error(out, m.n, "bad_message");

  if (!strcmp(m.type, "hello")) {
    ready_ = false;
    if ((m.seen & kHello) != kHello || m.proto != kProto || m.ntf != m.nds)
      return error(out, m.n, "bad_message");
    if (m.nlev > CORE_LEVELS || m.cars > CORE_CARS) return error(out, m.n, "building_too_large");
    if (m.ntf < m.nlev) return error(out, m.n, "bad_message");
    ready_ = core_init(&g_core, (int)m.nlev, (int)m.cars, (int)m.cap, m.t_open, m.t_close, m.t_p, m.tf, m.ds);
    price_ = m.price;
    choices_ = 0;
    return (size_t)snprintf(out, kMaxReply, "{\"type\":\"ready\",\"n\":%ld,\"fw\":\"%s\"}", m.n,
                            CHOOSE_FW_VERSION);
  }
  if (!strcmp(m.type, "choose")) {
    if (!ready_) return error(out, m.n, "no_hello");
    if ((m.seen & kChoose) != kChoose || m.ncars != g_core.ncars || m.src >= g_core.nlev ||
        m.dst >= g_core.nlev || m.src == m.dst)
      return error(out, m.n, "bad_message");
    int car = core_choose(&g_core, m.now, (int)m.src, (int)m.dst, (int)m.exclude, price_);
    if (car < 0) return error(out, m.n, "no_car");
    ++choices_;
    return (size_t)snprintf(out, kMaxReply, "{\"type\":\"result\",\"n\":%ld,\"car\":%d}", m.n, car);
  }
  return error(out, m.n, "bad_message");
}

}  // namespace choose
